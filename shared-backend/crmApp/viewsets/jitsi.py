"""
ViewSets for calls and for who is available for them
"""

import os

from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.exceptions import handle_unexpected_errors
from crmApp.models import JitsiCallSession, User, UserPresence
from crmApp.serializers import (
    JitsiCallSessionSerializer,
    JitsiInitiateCallSerializer,
    OnlineUserSerializer,
    UpdateCallStatusSerializer,
    UpdatePresenceSerializer,
    UserPresenceSerializer,
)
from crmApp.services.jitsi_service import ONGOING_STATUSES, CallError, jitsi_service
from crmApp.utils.profile_context import get_user_active_profile

RECORDING_EXTENSIONS = ['.mp4', '.webm', '.mkv', '.mp3', '.wav', '.m4a']


class HeartbeatMixin:
    """The apps use this action of either viewset."""
    
    @action(detail=False, methods=['post'])
    def heartbeat(self, request):
        """Show the user as online (called periodically by the apps)"""
        jitsi_service.heartbeat(request.user)
        return Response({'status': 'ok'})


class JitsiCallViewSet(HeartbeatMixin, viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for the user's calls. They don't see those of others,
    because everyone who knows the name of a room could join it.
    """
    serializer_class = JitsiCallSessionSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None  # Disable pagination for call history
    
    def get_queryset(self):
        """Query parameters: status"""
        # Not by participants: SQLite can't search in a JSON field
        calls = JitsiCallSession.objects.filter(Q(initiator=self.request.user) | Q(recipient=self.request.user))
        call_status = self.request.query_params.get('status')
        if call_status:
            calls = calls.filter(status=call_status)
        return calls.select_related('initiator', 'recipient', 'organization').order_by('-created_at')
    
    @action(detail=False, methods=['post'])
    def initiate_call(self, request):
        """
        Initiate a new call to another user.
        
        Request body:
        {
            "recipient_id": 123,  // optional, for 1-on-1 call
            "call_type": "video"  // "video" or "audio"
        }
        """
        return self._initiate_call(request.data)
    
    @action(detail=False, methods=['post'])
    def initiate_call_by_email(self, request):
        """
        Initiate a new call by looking up user by email.
        
        Request body:
        {
            "recipient_email": "user@example.com",
            "call_type": "video"  // "video" or "audio"
        }
        """
        email = request.data.get('recipient_email')
        if not email:
            return Response({'error': 'recipient_email is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        recipient = User.objects.filter(email=email).first()
        if not recipient:
            return Response({'error': f'No user found with email: {email}'}, status=status.HTTP_404_NOT_FOUND)
        return self._initiate_call({**request.data, 'recipient_id': recipient.id})
    
    @handle_unexpected_errors('Failed to initiate call: {e}', details=None)
    def _initiate_call(self, data):
        serializer = JitsiInitiateCallSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        try:
            call = jitsi_service.initiate_call(self.request.user, **serializer.validated_data)
        except CallError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'message': 'Call initiated successfully',
            'call_session': self.get_serializer(call).data
        }, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors('Failed to update call: {e}', details=None)
    def update_status(self, request, pk=None):
        """
        Update call status (answer, reject, end).
        
        Request body:
        {
            "action": "answer|reject|end"
        }
        """
        call = self.get_object()
        serializer = UpdateCallStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        update, message = {
            'answer': (jitsi_service.answer_call, 'Call answered'),
            'reject': (jitsi_service.reject_call, 'Call rejected'),
            'end': (jitsi_service.end_call, 'Call ended'),
        }[serializer.validated_data['action']]
        try:
            update(call, request.user)
        except CallError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'message': message, 'call_session': self.get_serializer(call).data})
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors('Failed to upload recording: {e}', details=None)
    def upload_recording(self, request, pk=None):
        """
        Upload a call recording file.
        
        Request: multipart/form-data with 'recording' file field
        """
        call = self.get_object()
        recording = request.FILES.get('recording')
        if not recording:
            return Response({'error': 'No recording file provided'}, status=status.HTTP_400_BAD_REQUEST)
        
        extension = os.path.splitext(recording.name)[1].lower()
        if extension not in RECORDING_EXTENSIONS:
            return Response(
                {'error': f'Invalid file type. Allowed: {", ".join(RECORDING_EXTENSIONS)}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
        call.recording_file.save(f"call_{call.id}_{call.room_name}_{timestamp}{extension}", recording)
        return Response({
            'message': 'Recording uploaded successfully',
            'recording_url': request.build_absolute_uri(call.recording_file.url),
            'call_session': self.get_serializer(call).data
        })
    
    @action(detail=False, methods=['get'])
    def active_calls(self, request):
        """Get the user's calls that are active"""
        calls = self.get_queryset().filter(status='active')
        return Response(self.get_serializer(calls, many=True).data)
    
    @action(detail=False, methods=['get'])
    def my_active_call(self, request):
        """Get user's current active call if any (including pending/ringing)"""
        presence = UserPresence.objects.filter(user=request.user).select_related('current_call').first()
        if presence and presence.current_call:
            if presence.current_call.status in ONGOING_STATUSES:
                return Response(self.get_serializer(presence.current_call).data)
            jitsi_service.set_presence(request.user, current_call=None, status='online')
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserPresenceViewSet(HeartbeatMixin, viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for the presence/status of the users in the user's organizations.
    They can only change their own, with update_my_status.
    """
    serializer_class = UserPresenceSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        organization_ids = self.request.user.user_profiles.filter(status='active').values('organization_id')
        return UserPresence.objects.filter(
            user__user_profiles__organization_id__in=organization_ids,
            user__user_profiles__status='active'
        ).distinct().select_related('user', 'current_call')
    
    @action(detail=False, methods=['get'])
    def online_users(self, request):
        """Get the users of the organization who are online and take calls"""
        profile = get_user_active_profile(request.user)
        if not profile or not profile.organization:
            return Response([])
        online_users = jitsi_service.get_online_users(profile.organization)
        return Response(OnlineUserSerializer(online_users, many=True).data)
    
    @action(detail=False, methods=['post', 'put', 'patch'])
    def update_my_status(self, request):
        """
        Update current user's presence status
        
        Request body:
        {
            "status": "online|busy|away|offline",
            "available_for_calls": true,  // optional
            "status_message": "In a meeting"  // optional
        }
        """
        serializer = UpdatePresenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        presence = jitsi_service.set_presence(request.user, **serializer.validated_data)
        return Response({
            'message': 'Status updated successfully',
            'presence': self.get_serializer(presence).data
        })
