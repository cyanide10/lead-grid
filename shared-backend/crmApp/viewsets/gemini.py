"""
Gemini AI ViewSet
Provides endpoints for AI-powered CRM assistance
"""

import json
import logging
import uuid

from asgiref.sync import sync_to_async
from django.http import StreamingHttpResponse
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.exceptions import handle_unexpected_errors
from crmApp.models import GeminiConversation
from crmApp.services.gemini.user_context import build_user_context
from crmApp.services.gemini_service import GeminiService
from crmApp.utils.profile_context import get_user_active_profile

logger = logging.getLogger(__name__)


def _event(event_type, **data):
    """A server-sent event."""
    return f"data: {json.dumps({'type': event_type, **data})}\n\n"


class GeminiViewSet(viewsets.ViewSet):
    """
    Chatting with the AI assistant, and the user's saved conversations.
    """
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['post'], url_path='chat')
    def chat(self, request):
        """
        Answer a message, piece by piece.

        POST /api/gemini/chat/

        Request body:
        {
            "message": "Show me all high-priority customers",
            "conversation_id": "optional-uuid",
            "history": [optional previous messages]
        }

        The response is a stream of server-sent events:
        - connected, with the conversation_id
        - message, with the next piece of the answer in content (many times)
        - completed, or error
        """
        user = request.user
        try:
            message = request.data.get('message')
            conversation_id = request.data.get('conversation_id') or str(uuid.uuid4())
            history = request.data.get('history', [])

            if not message:
                return Response(
                    {'error': 'Message is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            profile = get_user_active_profile(user)
            conversation, created = GeminiConversation.objects.get_or_create(
                conversation_id=conversation_id,
                defaults={
                    'user': user,
                    'organization_id': profile.organization_id if profile else None,
                    'messages': []
                }
            )
            if not created and conversation.user != user:
                return Response(
                    {'error': 'Conversation not found'},
                    status=status.HTTP_404_NOT_FOUND
                )

            if not history:
                history = [
                    {'role': msg['role'], 'content': msg['content']}
                    for msg in conversation.messages
                ]
            conversation.add_message('user', message)

        except Exception as e:
            logger.error(f"Error parsing request: {str(e)}", exc_info=True)
            return Response(
                {'error': f'Invalid request: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        async def events():
            answer = ''
            yield _event('connected', conversation_id=conversation_id)
            try:
                async for text in GeminiService().chat_stream(message, user, history):
                    answer += text
                    yield _event('message', content=text)
                if answer:
                    await sync_to_async(conversation.add_message, thread_sensitive=False)('assistant', answer)
                yield _event('completed', conversation_id=conversation_id)
            except Exception as e:
                logger.error(f"Error in stream: {str(e)}", exc_info=True)
                yield _event('error', error=f"Error in stream: {str(e)}")

        # Has to be an async generator: under ASGI, Django reads any other kind to
        # the end before it sends something, so the answer would come all at once
        response = StreamingHttpResponse(events(), content_type='text/event-stream')
        response['Cache-Control'] = 'no-cache'
        response['X-Accel-Buffering'] = 'no'
        return response

    @action(detail=False, methods=['get'], url_path='conversations')
    @handle_unexpected_errors(error='{e}', details=None)
    def list_conversations(self, request):
        """
        List the user's last 50 conversations, without their messages.

        GET /api/gemini/conversations/
        """
        conversations = GeminiConversation.objects.filter(user=request.user).order_by('-last_message_at')[:50]
        return Response([
            {
                'conversation_id': conversation.conversation_id,
                'title': conversation.title or 'New Conversation',
                'last_message_at': conversation.last_message_at.isoformat(),
                'message_count': len(conversation.messages),
                'created_at': conversation.created_at.isoformat()
            }
            for conversation in conversations
        ])

    @action(detail=False, methods=['get'], url_path='conversations/(?P<conversation_id>[^/.]+)')
    @handle_unexpected_errors(error='{e}', details=None)
    def get_conversation(self, request, conversation_id=None):
        """
        Get a conversation with its messages.

        GET /api/gemini/conversations/{conversation_id}/
        """
        conversation = self._get_conversation(conversation_id)
        if not conversation:
            return Response({'error': 'Conversation not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            'conversation_id': conversation.conversation_id,
            'title': conversation.title or 'New Conversation',
            'messages': conversation.messages,
            'last_message_at': conversation.last_message_at.isoformat(),
            'created_at': conversation.created_at.isoformat()
        })

    @get_conversation.mapping.delete
    @handle_unexpected_errors(error='{e}', details=None)
    def delete_conversation(self, request, conversation_id=None):
        """
        Delete a conversation.

        DELETE /api/gemini/conversations/{conversation_id}/
        """
        conversation = self._get_conversation(conversation_id)
        if not conversation:
            return Response({'error': 'Conversation not found'}, status=status.HTTP_404_NOT_FOUND)
        conversation.delete()
        return Response({'message': 'Conversation deleted'})

    def _get_conversation(self, conversation_id):
        return GeminiConversation.objects.filter(conversation_id=conversation_id, user=self.request.user).first()

    @action(detail=False, methods=['get'], url_path='status')
    @handle_unexpected_errors(error='{e}', details=None)
    def status_check(self, request):
        """
        Is the assistant configured, and what does it know about the user?

        GET /api/gemini/status/
        """
        service = GeminiService()
        try:
            user_context = build_user_context(request.user)
        except Exception as e:
            logger.warning(f"Could not get user context: {str(e)}")
            user_context = None

        # Only checks that the key looks like one, not that Google accepts it
        key_looks_valid = bool(service.api_key) and len(service.api_key) > 20
        return Response({
            'available': key_looks_valid,
            'model': service.model_name,
            'api_key_configured': bool(service.api_key),
            'api_key_format_valid': key_looks_valid,
            'api_test_error': None,
            'user_context': user_context and {
                'user_id': user_context['user_id'],
                'organization_id': user_context['organization_id'],
                'role': user_context['role'],
                'permissions_count': len(user_context['permissions'])
            }
        })
