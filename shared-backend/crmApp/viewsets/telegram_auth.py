"""
Telegram Login Widget Authentication
Handles web-based Telegram authentication using Telegram Login Widget
"""
import logging
from html import escape

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from crmApp.models import TelegramUser
from crmApp.services.telegram_auth_service import TelegramAuthService
from crmApp.services.telegram_service import TelegramService
from crmApp.utils.queries import find_by_id

logger = logging.getLogger(__name__)


def describe_profile(profile):
    organization = profile.organization
    return {
        'id': profile.id,
        'profile_type': profile.profile_type,
        'organization': {'id': organization.id, 'name': organization.name} if organization else None,
    }


def _sign_in(user):
    """Get what the web app needs to sign the user in."""
    token, _ = Token.objects.get_or_create(user=user)
    profiles = user.user_profiles.filter(status='active').select_related('organization')
    return {
        'success': True,
        'token': token.key,
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'full_name': user.full_name,
            'profiles': [describe_profile(profile) for profile in profiles]
        },
    }


@api_view(['POST'])
@permission_classes([AllowAny])
def telegram_login_widget_auth(request):
    """
    Handle authentication from Telegram Login Widget.
    
    Expected data from Telegram:
    - id: Telegram user ID (chat_id)
    - first_name: User's first name
    - last_name: User's last name (optional)
    - username: Telegram username (optional)
    - photo_url: User's photo (optional)
    - auth_date: Unix timestamp of authentication
    - hash: Verification hash
    
    Returns:
        - If user already linked: token and user data
        - If user not linked: the Telegram account, to link with telegram_link_account
    """
    auth_data = request.data
    if not TelegramAuthService.is_from_login_widget(auth_data):
        return Response(
            {'error': 'Invalid Telegram authentication data'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    telegram_id = auth_data.get('id')
    telegram_user = TelegramAuthService.get_or_create_telegram_user(
        chat_id=telegram_id,
        telegram_username=auth_data.get('username'),
        first_name=auth_data.get('first_name', ''),
        last_name=auth_data.get('last_name', '')
    )
    
    user = telegram_user.user
    if user and telegram_user.is_authenticated:
        TelegramService().send_message(
            chat_id=telegram_id,
            text=(
                f"✅ <b>Successfully authenticated via web!</b>\n\n"
                f"Welcome back, {escape(user.full_name, quote=False)}!\n\n"
                f"Your web and Telegram accounts are now synced.\n"
                f"You can use the bot to manage your CRM on the go."
            )
        )
        logger.info(f"Telegram user {telegram_id} signed in as {user.email}")
        return Response({
            **_sign_in(user),
            'telegram_linked': True,
            'message': 'Successfully authenticated with Telegram'
        })
    
    TelegramService().send_message(
        chat_id=telegram_id,
        text=(
            "👋 <b>Welcome to LeadGrid CRM!</b>\n\n"
            "To complete your authentication, please:\n"
            "1. Enter your CRM email and password on the web page\n"
            "2. Or create a new account if you don't have one\n\n"
            "Once linked, you'll be able to use both web and Telegram seamlessly!"
        )
    )
    return Response({
        'success': False,
        'telegram_linked': False,
        'telegram_user': {
            'telegram_id': telegram_id,
            'first_name': auth_data.get('first_name', ''),
            'last_name': auth_data.get('last_name', ''),
            'username': auth_data.get('username'),
            'photo_url': auth_data.get('photo_url'),
        },
        'message': 'Telegram account not linked. Please log in or register to link your account.',
        'action_required': 'link_account'
    })


@api_view(['POST'])
@permission_classes([AllowAny])
def telegram_link_account(request):
    """
    Link a Telegram account to an existing CRM user account.
    
    Expected data:
    - telegram_id: Telegram user ID
    - email: CRM account email
    - password: CRM account password
    
    Returns:
        Token and user data
    """
    telegram_id = request.data.get('telegram_id')
    email = request.data.get('email')
    password = request.data.get('password')
    if not all([telegram_id, email, password]):
        return Response(
            {'error': 'Missing required fields: telegram_id, email, password'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    user = TelegramAuthService.find_user_by_email(email)
    if not user or not user.check_password(password):
        return Response(
            {'error': 'Invalid email or password'},
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    telegram_user = find_by_id(TelegramUser.objects, telegram_id, field='chat_id')
    if not telegram_user:
        return Response(
            {'error': 'Telegram user not found. Please try logging in with Telegram again.'},
            status=status.HTTP_404_NOT_FOUND
        )
    if telegram_user.user and telegram_user.user != user:
        return Response(
            {'error': 'This Telegram account is already linked to another user.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    telegram_user.authenticate(user)
    TelegramService().send_message(
        chat_id=telegram_id,
        text=(
            f"🎉 <b>Account linked successfully!</b>\n\n"
            f"Your Telegram account is now connected to:\n"
            f"<b>Email:</b> {user.email}\n"
            f"<b>Name:</b> {escape(user.full_name, quote=False)}\n\n"
            f"You can now use the bot to manage your CRM!\n"
            f"Type /help to see available commands."
        )
    )
    logger.info(f"Telegram user {telegram_id} linked to {user.email}")
    return Response({**_sign_in(user), 'message': 'Account linked successfully'})
