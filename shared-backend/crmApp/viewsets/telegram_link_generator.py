"""
Links that sign a user in to the Telegram bot
"""
import logging

from django.conf import settings
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.models import UserProfile
from crmApp.services.telegram_auth_service import TelegramAuthService
from crmApp.utils.profile_context import get_user_active_profile
from crmApp.utils.queries import find_by_id
from crmApp.viewsets.telegram_auth import describe_profile

logger = logging.getLogger(__name__)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def generate_telegram_link(request):
    """
    Generate a link that opens the Telegram bot and signs the user in there,
    and the code in it, which they can also send to the bot themselves: /start ABC123
    
    GET /api/telegram/generate-link/
    
    The bot uses the profile with the given profile_id, or else the user's active one.
    
    Response:
    {
        "telegram_link": "https://t.me/LeadGrid_bot?start=ABC123",
        "auth_code": "ABC123",
        "bot_username": "LeadGrid_bot",
        "expires_in": 300,
        "user": {...},
        "profile": {...}
    }
    """
    user = request.user
    profile_id = request.data.get('profile_id') or request.query_params.get('profile_id')
    if profile_id:
        profile = find_by_id(UserProfile.objects.filter(user=user, status='active'), profile_id)
        error = 'Profile not found or not active'
    else:
        profile = get_user_active_profile(user)
        error = 'No active profile found'
    if not profile:
        return Response({'error': error}, status=status.HTTP_404_NOT_FOUND)
    
    code = TelegramAuthService.create_code(profile)
    logger.info(f"Generated Telegram link for user {user.email} (profile: {profile.profile_type})")
    return Response({
        'telegram_link': f"https://t.me/{settings.TG_BOT_USERNAME}?start={code}",
        'auth_code': code,
        'bot_username': settings.TG_BOT_USERNAME,
        'expires_in': TelegramAuthService.LOGIN_CODE_EXPIRY,
        'user': {
            'id': user.id,
            'email': user.email,
            'full_name': user.full_name,
        },
        'profile': describe_profile(profile)
    })
