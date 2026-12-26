"""
Pusher Authentication Endpoint
Required for private channels
"""

import logging

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.services.pusher_service import pusher_service

logger = logging.getLogger(__name__)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def pusher_auth(request):
    """
    Authenticate Pusher private channel subscription
    
    POST /api/pusher/auth/
    {
        "socket_id": "123.456",
        "channel_name": "private-user-123"
    }
    """
    socket_id = request.data.get('socket_id')
    channel_name = request.data.get('channel_name')
    
    if not socket_id or not channel_name:
        return Response(
            {'error': 'socket_id and channel_name are required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Users can only listen to their own channel
    if channel_name.startswith('private-user-'):
        try:
            user_id = int(channel_name.split('-')[-1])
        except ValueError:
            return Response(
                {'error': 'Invalid channel name format'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if user_id != request.user.id:
            return Response(
                {'error': 'Unauthorized - you can only subscribe to your own channel'},
                status=status.HTTP_403_FORBIDDEN
            )
    
    if not pusher_service.pusher:
        logger.error("Pusher is not installed or not configured")
        return Response(
            {'error': 'Pusher not configured'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
    try:
        return Response(pusher_service.pusher.authenticate(channel=channel_name, socket_id=socket_id))
    except Exception as e:
        logger.error(f"Pusher authentication failed: {e}", exc_info=True)
        return Response(
            {'error': 'Authentication failed'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
