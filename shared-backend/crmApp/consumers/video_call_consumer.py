"""
WebSocket Consumer for Video Call Notifications
Provides real-time updates for Jitsi video calls without Pusher
"""
import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

logger = logging.getLogger(__name__)


@database_sync_to_async
def get_user_by_token(token):
    """Get the user that a token belongs to: a JWT, or one of the legacy tokens. None if it isn't valid."""
    try:
        authentication = JWTAuthentication()
        return authentication.get_user(authentication.get_validated_token(token.encode()))
    except AuthenticationFailed:
        pass
    try:
        return TokenAuthentication().authenticate_credentials(token)[0]
    except AuthenticationFailed:
        return None


class VideoCallConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time video call notifications
    Each user connects to their private channel: video_call_{user_id}
    
    Browsers can't send an Authorization header with a WebSocket. Instead, they pass the token
    as a subprotocol: new WebSocket(url, ['bearer', token]). It doesn't belong in the URL,
    because URLs are written to server logs.
    """
    
    async def connect(self):
        """Accept the connection if it's for the calls of the user themselves"""
        self.user_id = self.scope['url_route']['kwargs']['user_id']
        self.room_group_name = None
        
        protocol, *tokens = self.scope['subprotocols'] or ['']
        user = await get_user_by_token(tokens[0]) if protocol == 'bearer' and tokens else None
        if not user or user.id != int(self.user_id):
            logger.warning(f"[WebSocket] Refused a connection for user {self.user_id}")
            await self.close()
            return
        
        self.room_group_name = f'video_call_{user.id}'
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept(protocol)
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'message': 'Connected to video call notifications',
            'user_id': self.user_id
        }))
        logger.info(f"[WebSocket] User {self.user_id} connected")
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        if self.room_group_name:
            logger.info(f"[WebSocket] User {self.user_id} disconnected (code: {close_code})")
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)
    
    async def receive(self, text_data):
        """Handle messages received from WebSocket (ping/pong for keep-alive)"""
        try:
            data = json.loads(text_data)
            
            # Handle ping for keep-alive
            if data.get('type') == 'ping':
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'timestamp': data.get('timestamp')
                }))
                
        except Exception as e:
            logger.error(f"[WebSocket] Receive error: {e}")
    
    async def video_call_event(self, event):
        """
        Handle video call events from channel layer
        This method is called when a message is sent to the group
        """
        try:
            # Send message to WebSocket
            await self.send(text_data=json.dumps(event['data']))
            logger.info(f"[WebSocket] Sent {event['data'].get('event')} to user {self.user_id}")
            
        except Exception as e:
            logger.error(f"[WebSocket] Send error: {e}")
