"""
Audio and video calls between users through Jitsi: on 8x8's servers if the settings
have credentials for them, or else on the public server, where everyone can join a
room whose name they know.
"""

import hashlib
import logging
import time
import uuid
from datetime import timedelta

import jwt
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.utils import timezone

from crmApp.models import Activity, JitsiCallSession, User, UserPresence, UserProfile
from crmApp.utils.profile_context import get_user_active_profile

logger = logging.getLogger(__name__)

PUBLIC_SERVER = 'meet.jit.si'

ONGOING_STATUSES = ('pending', 'ringing', 'active')


class CallError(Exception):
    """Something that can't be done with a call. The message is for the user."""


class JitsiService:
    """Service for managing calls and showing who is available for them."""
    
    def __init__(self):
        self.app_id = settings.JITSI_8X8_APP_ID
        self.api_key = settings.JITSI_8X8_API_KEY
        self.kid = settings.JITSI_8X8_KID
        self.algorithm = settings.JITSI_JWT_ALGORITHM
        self.jwt_expires_in = settings.JITSI_JWT_EXPIRES_IN
        
        force_public = settings.JITSI_USE_PUBLIC_SERVER.lower() == 'true'
        self.use_public_server = force_public or not self.app_id or not self.api_key
        self.server_domain = PUBLIC_SERVER if self.use_public_server else settings.JITSI_SERVER
        logger.info(f"Calls use the Jitsi server {self.server_domain}")
    
    # Joining a call
    
    def generate_room_name(self, initiator_id, recipient_id=None):
        """
        Generate a unique room name for a call session.
        Format: crm-{timestamp}-{hash}
        """
        timestamp = timezone.now().strftime('%Y%m%d%H%M%S')
        unique_string = f"{initiator_id}-{recipient_id or 'group'}-{uuid.uuid4().hex[:8]}"
        hash_part = hashlib.md5(unique_string.encode()).hexdigest()[:8]
        return f"crm-{timestamp}-{hash_part}"
    
    def generate_jwt_token(self, user, room_name, moderator=True):
        """Generate the token that lets a user into a room on 8x8's servers. None for the public server."""
        if self.use_public_server:
            return None
        
        now = int(time.time())
        payload = {
            'iss': 'chat',  # Always this for 8x8
            'sub': self.app_id,
            'aud': 'jitsi',  # Always this for 8x8
            'iat': now,
            'nbf': now,
            'exp': now + self.jwt_expires_in,
            'room': room_name,
            'context': {
                'user': {
                    'id': str(user.id),
                    'name': user.full_name,
                    'email': user.email,
                    'avatar': '',
                    'moderator': str(moderator).lower(),
                },
                'features': {
                    'livestreaming': 'false',
                    'recording': 'true',
                    'transcription': 'false',
                    'outbound-call': 'false',
                }
            }
        }
        # The API key is the private key for signing
        return jwt.encode(
            payload,
            self.api_key,
            algorithm=self.algorithm,
            headers={'kid': self.kid} if self.kid else None
        )
    
    def get_video_url(self, call, user):
        """Get what a user needs to join a call. Without a token on the public server."""
        return {
            'video_url': self._get_room_url(call),
            'jwt_token': self.generate_jwt_token(user, call.room_name, moderator=call.initiator_id == user.id),
            'room_name': call.room_name,
            'app_id': None if self.use_public_server else self.app_id,
            'server_domain': self.server_domain,
            'error': None
        }
    
    def _get_room_url(self, call):
        if self.use_public_server:
            return f"https://{self.server_domain}/{call.room_name}"
        return f"https://{self.server_domain}/{self.app_id}/{call.room_name}"
    
    # The course of a call
    
    def initiate_call(self, initiator, recipient=None, call_type='video'):
        """
        Start a call and let the recipient know.
        
        Args:
            recipient: The user to call. None for a group call
            call_type: 'audio' or 'video'
        
        Raises:
            CallError: If the recipient isn't available
        """
        profile = get_user_active_profile(initiator)
        if not profile:
            raise CallError("User must have an active profile")
        if recipient == initiator:
            raise CallError("Cannot call yourself")
        if recipient and not self._can_be_called(recipient):
            raise CallError(f"{recipient.full_name} is not available for calls")
        
        call = JitsiCallSession.objects.create(
            room_name=self.generate_room_name(initiator.id, recipient.id if recipient else None),
            call_type=call_type,
            status='pending',
            initiator=initiator,
            recipient=recipient,
            participants=[initiator.id] + ([recipient.id] if recipient else []),
            organization=profile.organization,  # Users can also make calls without one
            jitsi_server=self.server_domain
        )
        logger.info(f"Call {call.id} started by {initiator.username}")
        
        self.set_presence(initiator, current_call=call, status='busy')
        if recipient:
            # The apps also ask for the current call, to show one that is coming in.
            # update() because this doesn't mean that the recipient is online
            UserPresence.objects.filter(user=recipient).update(current_call=call)
        self._notify_participants(call, 'call-initiated')
        return call
    
    def answer_call(self, call, user):
        if call.status not in ('pending', 'ringing'):
            raise CallError("Call is not in answerable state")
        
        call.status = 'active'
        call.started_at = call.started_at or timezone.now()
        call.save()
        
        self.set_presence(user, current_call=call, status='busy')
        self._notify_participants(call, 'call-answered')
    
    def reject_call(self, call, user):
        if call.recipient != user:
            raise CallError("Only the recipient can reject this call")
        
        call.status = 'rejected'
        call.ended_at = timezone.now()
        call.save()
        
        self._clear_current_call(call)
        self._notify_participants(call, 'call-rejected')
    
    def end_call(self, call, user):
        """End a call, and add it to the activities. Does nothing if it had already ended."""
        if call.status in ('completed', 'rejected', 'cancelled', 'failed'):
            return
        
        call.status = 'completed'
        call.ended_at = timezone.now()
        if call.started_at:
            call.duration_seconds = int((call.ended_at - call.started_at).total_seconds())
        call.save()
        logger.info(f"Call {call.id} ended by {user.username} after {call.duration_formatted}")
        
        self._clear_current_call(call)
        self._log_activity(call)
        self._notify_participants(call, 'call-ended')
    
    def _log_activity(self, call):
        """Add an answered call between two users to the activities."""
        if not call.duration_seconds or not call.initiator or not call.recipient:
            return
        
        recipient = call.recipient
        call_type = "Video Call" if call.call_type == 'video' else "Audio Call"
        try:
            Activity.objects.create(
                organization=call.organization,
                activity_type='call',
                title=f"{call_type} with {recipient.full_name}",
                description=(
                    f"{call_type} between {call.initiator.username} and {recipient.full_name} ({recipient.email})\n"
                    f"Duration: {call.duration_formatted}\n"
                    f"Room: {call.room_name}"
                ),
                customer_name=recipient.full_name,
                phone_number=recipient.email,  # There is no field for the email address
                call_duration=call.duration_seconds,
                duration_minutes=call.duration_seconds // 60,
                status='completed',
                scheduled_at=call.started_at,
                completed_at=call.ended_at,
                created_by=call.initiator,
                video_call_room=call.room_name,
                video_call_url=self._get_room_url(call),
            )
        except Exception as e:
            # Calls without an organization can't have one
            logger.error(f"Failed to create activity for call {call.id}: {e}")
    
    def _notify_participants(self, call, event):
        """
        Send an event to the participants over their WebSockets: 'call-initiated',
        'call-answered', 'call-rejected' or 'call-ended'. If that fails, the call goes on.
        """
        channel_layer = get_channel_layer()
        if not channel_layer:
            return
        
        def isoformat(moment):
            return moment.isoformat() if moment else None
        
        for user in User.objects.filter(id__in=call.participants or []):
            try:
                async_to_sync(channel_layer.group_send)(f'video_call_{user.id}', {
                    'type': 'video_call_event',
                    'data': {
                        'event': event,
                        'data': {
                            'id': call.id,
                            'room_name': call.room_name,
                            'call_type': call.call_type,
                            'status': call.status,
                            'initiator': call.initiator_id,
                            'initiator_name': call.initiator.full_name if call.initiator else None,
                            'recipient': call.recipient_id,
                            'recipient_name': call.recipient.full_name if call.recipient else None,
                            'jitsi_url': self.get_video_url(call, user),
                            'created_at': isoformat(call.created_at),
                            'started_at': isoformat(call.started_at),
                            'ended_at': isoformat(call.ended_at),
                            'duration_seconds': call.duration_seconds,
                            'participants': call.participants,
                        }
                    }
                })
            except Exception as e:
                logger.error(f"Failed to send {event} of call {call.id} to user {user.id}: {e}")
    
    # Who is available
    
    def set_presence(self, user, **values):
        """Update fields of the user's presence. This also counts as having seen them."""
        presence, _ = UserPresence.objects.update_or_create(user=user, defaults=values)
        return presence
    
    def heartbeat(self, user):
        """Show the user as online, or still as busy during a call."""
        in_call = UserPresence.objects.filter(
            user=user, status='busy', current_call__status__in=ONGOING_STATUSES
        ).exists()
        return self.set_presence(user, status='busy' if in_call else 'online')
    
    def _can_be_called(self, user):
        # Users who are offline can be called, too: they see the call when they come online
        presence, _ = UserPresence.objects.get_or_create(
            user=user,
            defaults={'status': 'online', 'available_for_calls': True}
        )
        return presence.status == 'offline' or (presence.status != 'busy' and presence.available_for_calls)
    
    def _clear_current_call(self, call):
        UserPresence.objects.filter(current_call=call).update(current_call=None, status='online')
    
    def get_online_users(self, organization):
        """Get the presence of an organization's users who are online and take calls."""
        members = UserProfile.objects.filter(organization=organization, status='active')
        return UserPresence.objects.filter(
            last_seen__gte=timezone.now() - timedelta(minutes=5),
            available_for_calls=True,
            user_id__in=members.values('user_id')
        ).select_related('user')


# Singleton instance
jitsi_service = JitsiService()
