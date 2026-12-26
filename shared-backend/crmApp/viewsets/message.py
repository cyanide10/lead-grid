"""
Message ViewSet
API endpoints for messaging functionality
"""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.models import User
from crmApp.serializers.auth import UserSerializer
from crmApp.serializers.message import (
    ConversationSerializer,
    MessageCreateSerializer,
    MessageSerializer,
)
from crmApp.services.message_service import MessageService


class MessageViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for the messages that the user sent or received. They can't be changed afterwards."""
    
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return MessageService.get_own_messages(self.request.user).order_by('-created_at')
    
    @action(detail=False, methods=['post'])
    def send(self, request):
        """
        Send a message to another user
        
        POST /api/messages/send/
        {
            "recipient_id": 123,
            "content": "Hello!",
            "subject": "Optional subject",
            "related_lead_id": 456,  // optional
            "related_deal_id": 789,  // optional
            "related_customer_id": 101,  // optional
            "attachments": []  // optional
        }
        """
        serializer = MessageCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        message = MessageService.send_message(sender=request.user, **serializer.validated_data)
        return Response(self.get_serializer(message).data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """Mark a message as read"""
        message = self.get_object()
        if message.recipient != request.user:
            return Response(
                {'error': 'You can only mark your own received messages as read'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        MessageService.mark_as_read([message], request.user)
        return Response(self.get_serializer(message).data)
    
    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        """Get unread message count for current user"""
        return Response({'unread_count': MessageService.get_unread_count(request.user)})
    
    @action(detail=False, methods=['get'])
    def recipients(self, request):
        """Get the users that the current user can start a conversation with"""
        recipients = MessageService.get_available_recipients(request.user)
        return Response(UserSerializer(recipients, many=True, context={'request': request}).data)
    
    @action(detail=False, methods=['get'])
    def with_user(self, request):
        """
        Get the latest messages with a specific user, oldest first, and mark them as read
        
        GET /api/messages/with_user/?user_id=123
        """
        user_id = request.query_params.get('user_id')
        if not user_id:
            return Response(
                {'error': 'user_id parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        other_user = User.objects.filter(id=user_id).first() if user_id.isdecimal() else None
        if not other_user:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
        
        messages = MessageService.get_messages(request.user, other_user)
        MessageService.mark_as_read(messages, request.user)
        return Response(self.get_serializer(messages, many=True).data)


class ConversationViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for the user's conversations with other users"""
    
    serializer_class = ConversationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return MessageService.get_conversations(self.request.user)
