"""
Message Serializers
"""

from rest_framework import serializers

from crmApp.models import Conversation, Customer, Deal, Lead, Message, User
from crmApp.serializers.auth import UserSerializer


class ParticipantSerializer(UserSerializer):
    """
    A user in a list of messages or conversations. Looks each of them up only once
    per response, because all messages of a conversation are between the same two.
    """
    
    def to_representation(self, user):
        participants = self.context.setdefault('participants', {})
        if user.id not in participants:
            participants[user.id] = super().to_representation(user)
        return participants[user.id]


class MessageSerializer(serializers.ModelSerializer):
    """Serializer for Message model"""
    
    sender = ParticipantSerializer(read_only=True)
    recipient = ParticipantSerializer(read_only=True)
    sender_email = serializers.CharField(source='sender.email', read_only=True)
    recipient_email = serializers.CharField(source='recipient.email', read_only=True)
    
    class Meta:
        model = Message
        fields = [
            'id', 'sender', 'recipient',
            'sender_email', 'recipient_email', 'message_type', 'subject',
            'content', 'organization', 'is_read', 'read_at',
            'related_lead', 'related_deal', 'related_customer',
            'attachments', 'created_at', 'updated_at'
        ]
        read_only_fields = fields


class MessageCreateSerializer(serializers.Serializer):
    """Serializer for sending a message. Its data are the arguments of MessageService.send_message()"""
    
    recipient_id = serializers.PrimaryKeyRelatedField(
        source='recipient',
        queryset=User.objects.all(),
        error_messages={'does_not_exist': 'Recipient not found'}
    )
    content = serializers.CharField(max_length=5000)
    subject = serializers.CharField(required=False, allow_blank=True, max_length=255)
    related_lead_id = serializers.PrimaryKeyRelatedField(
        source='related_lead', queryset=Lead.objects.all(), required=False, allow_null=True
    )
    related_deal_id = serializers.PrimaryKeyRelatedField(
        source='related_deal', queryset=Deal.objects.all(), required=False, allow_null=True
    )
    related_customer_id = serializers.PrimaryKeyRelatedField(
        source='related_customer', queryset=Customer.objects.all(), required=False, allow_null=True
    )
    attachments = serializers.ListField(child=serializers.DictField(), required=False)


class ConversationSerializer(serializers.ModelSerializer):
    """Serializer for Conversation model"""
    
    participant1 = ParticipantSerializer(read_only=True)
    participant2 = ParticipantSerializer(read_only=True)
    last_message = MessageSerializer(read_only=True)
    other_participant = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Conversation
        fields = [
            'id', 'participant1', 'participant2', 'other_participant',
            'organization', 'last_message', 'last_message_at',
            'unread_count_participant1', 'unread_count_participant2',
            'unread_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_other_participant(self, obj):
        """Get the other participant (not the current user)"""
        other_participant = obj.get_other_participant(self.context['request'].user)
        return ParticipantSerializer(other_participant, context=self.context).data
    
    def get_unread_count(self, obj):
        """Get unread count for current user"""
        return obj.get_unread_count(self.context['request'].user)
