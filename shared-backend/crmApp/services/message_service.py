"""
Messages between users, and the conversations that they form.
"""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from crmApp.models import Conversation, Message, User, UserProfile
from crmApp.services.pusher_service import pusher_service
from crmApp.utils.profile_context import get_active_profile_organization, get_user_active_profile


def _between(user, other_user, field='sender', other_field='recipient'):
    """A filter for what connects two users, in either direction."""
    return Q(**{field: user, other_field: other_user}) | Q(**{field: other_user, other_field: user})


def _in_active_organization(queryset, user):
    """
    Vendors and employees only see what belongs to their organization.
    Customers see everything: they deal with several organizations.
    """
    organization = get_active_profile_organization(user)
    return queryset.filter(organization=organization) if organization else queryset


class MessageService:
    """Service for handling messages"""
    
    # Reading
    
    @staticmethod
    def get_own_messages(user):
        """Get the messages that the user sent or received."""
        messages = Message.objects.filter(Q(sender=user) | Q(recipient=user))
        return _in_active_organization(messages, user).select_related('sender', 'recipient')
    
    @staticmethod
    def get_messages(user, other_user, limit=500):
        """Get the latest messages between two users, oldest first."""
        messages = MessageService.get_own_messages(user).filter(_between(user, other_user))
        return list(messages.order_by('-created_at', '-id')[:limit])[::-1]
    
    @staticmethod
    def get_conversations(user):
        """Get the user's conversations, the most recent first."""
        conversations = Conversation.objects.filter(Q(participant1=user) | Q(participant2=user))
        return _in_active_organization(conversations, user).select_related(
            'participant1', 'participant2', 'last_message__sender', 'last_message__recipient'
        ).order_by('-last_message_at')
    
    @staticmethod
    def get_unread_count(user):
        return MessageService.get_own_messages(user).filter(recipient=user, is_read=False).count()
    
    @staticmethod
    def mark_as_read(messages, user):
        """Mark the messages that were sent to the user as read, and tell the senders."""
        messages = [message for message in messages if message.recipient_id == user.id and not message.is_read]
        if not messages:
            return
        
        for message in messages:
            message.mark_as_read()
            pusher_service.mark_message_read(message, user)
        
        for sender_id, organization_id in {(message.sender_id, message.organization_id) for message in messages}:
            conversation = Conversation.objects.filter(
                _between(user.id, sender_id, 'participant1', 'participant2'),
                organization=organization_id
            ).first()
            if conversation:
                MessageService._store_unread_count(conversation, user)
        pusher_service.send_unread_count_update(user, MessageService.get_unread_count(user))
    
    @staticmethod
    def _store_unread_count(conversation, user):
        """Update how many messages of a conversation the user hasn't read."""
        conversation.update_unread_count(user, Message.objects.filter(
            sender=conversation.get_other_participant(user),
            recipient=user,
            organization=conversation.organization_id,
            is_read=False
        ).count())
    
    # Sending
    
    @staticmethod
    def send_message(sender, recipient, **fields):
        """
        Send a message and show it to the recipient right away.
        
        Args:
            fields: The other fields of the message, such as its content
        
        Raises:
            PermissionDenied: If the sender may not write to the recipient
        """
        organization = MessageService._get_organization(sender, recipient)
        
        with transaction.atomic():
            message = Message.objects.create(sender=sender, recipient=recipient, organization=organization, **fields)
            conversation = MessageService.get_or_create_conversation(sender, recipient, organization)
            conversation.last_message = message
            conversation.last_message_at = message.created_at
            conversation.save(update_fields=['last_message', 'last_message_at', 'updated_at'])
            MessageService._store_unread_count(conversation, recipient)
        
        pusher_service.send_message(message, conversation)
        return message
    
    @staticmethod
    def _get_organization(sender, recipient):
        """
        Get the organization that a new message belongs to.
        
        Everyone may reply. Vendors may also write to anyone first,
        employees only to their vendor, and customers to nobody.
        """
        profile = get_user_active_profile(sender)
        if not profile:
            raise PermissionDenied('No active profile found for this organization')
        
        earlier_messages = Message.objects.filter(_between(sender, recipient))
        if profile.profile_type == 'customer':
            # They reply to the organization that wrote to them, since they don't have one
            last_message = earlier_messages.order_by('-created_at').first()
            if not last_message:
                raise PermissionDenied(
                    'Customers can only reply to existing conversations. '
                    'Only vendors and employees can initiate new conversations.'
                )
            return last_message.organization
        
        organization = profile.organization
        if profile.profile_type == 'employee' and not earlier_messages.filter(organization=organization).exists():
            if not MessageService._get_vendors(organization).filter(id=recipient.id).exists():
                raise PermissionDenied('Employees can only initiate conversations with their vendor.')
        return organization
    
    @staticmethod
    def get_or_create_conversation(user, other_user, organization):
        # The one with the smaller ID comes first, so that two users always have the same conversation
        participant1, participant2 = sorted([user, other_user], key=lambda participant: participant.id)
        conversation, _ = Conversation.objects.get_or_create(
            participant1=participant1,
            participant2=participant2,
            organization=organization,
            defaults={'last_message_at': timezone.now()}
        )
        return conversation
    
    @staticmethod
    def get_available_recipients(sender):
        """
        Get the users to choose from for a new conversation: a vendor's employees,
        or an employee's vendor. None for customers, who can only reply.
        """
        profile = get_user_active_profile(sender)
        if not profile or not profile.organization:
            return User.objects.none()
        
        if profile.profile_type == 'vendor':
            recipients = User.objects.filter(
                employee_profiles__organization=profile.organization,
                employee_profiles__status='active'
            )
        elif profile.profile_type == 'employee':
            recipients = MessageService._get_vendors(profile.organization)
        else:
            return User.objects.none()
        return recipients.exclude(id=sender.id).distinct().order_by('id')
    
    @staticmethod
    def _get_vendors(organization):
        if not organization:
            return User.objects.none()
        # All conditions in one filter(), so that they apply to the same profile
        return User.objects.filter(
            user_profiles__in=UserProfile.objects.filter(
                organization=organization,
                profile_type='vendor',
                status='active'
            )
        )
