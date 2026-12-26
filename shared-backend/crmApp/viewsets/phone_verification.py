"""
Phone Verification API Endpoints
Handles phone number-based authentication for Telegram bot linking

The code is also in the answer to the request for it, because the apps show it.
So it proves who the user is, but not that the phone number is theirs.
"""
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from crmApp.models import PhoneVerification
from crmApp.services.sms_service import SMSService
from crmApp.services.telegram_auth_service import TelegramAuthService

logger = logging.getLogger(__name__)


def _error(message):
    return Response({'error': message}, status=status.HTTP_400_BAD_REQUEST)


def _get_chat_id(request):
    chat_id = request.data.get('telegram_chat_id')
    try:
        return int(chat_id) if chat_id else None
    except (TypeError, ValueError) as e:
        raise ValidationError({'telegram_chat_id': ['A valid integer is required.']}) from e


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def send_verification_code(request):
    """
    Send verification code to phone number.
    
    POST /api/telegram/send-verification-code/
    
    Body:
    {
        "phone_number": "+1234567890",
        "telegram_chat_id": 123456789  # Optional, if linking existing Telegram account
    }
    
    Returns:
    {
        "success": true,
        "message": "Verification code sent to +1234567890",
        "phone_number": "+1234567890",
        "expires_in": 900,  # seconds
        "verification_id": 1,
        "verification_code": "123456",
        "verification_url": "http://localhost:5173/verify-telegram?code=123456&phone=%2B1234567890"
    }
    """
    phone_number = str(request.data.get('phone_number') or '')
    if not phone_number:
        return _error('Phone number is required')
    
    sms_service = SMSService()
    is_valid, error = sms_service.validate_phone_number(phone_number)
    if not is_valid:
        return _error(error)
    phone_number = sms_service.normalize_phone_number(phone_number)
    
    verification = PhoneVerification.create_verification(
        user=request.user,
        phone_number=phone_number,
        telegram_chat_id=_get_chat_id(request)
    )
    code = verification.verification_code
    base_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:5173')
    verification_url = f"{base_url}/verify-telegram?{urlencode({'code': code, 'phone': phone_number})}"
    
    # Not an error for the user if it fails, because the apps show the code
    sent, error = sms_service.send_verification_code(phone_number, code, verification_url)
    if not sent:
        logger.error(f"Failed to send SMS to {phone_number}: {error}")
    
    return Response({
        'success': True,
        'message': f"Verification code sent to {phone_number}",
        'phone_number': phone_number,
        'expires_in': int((verification.expires_at - timezone.now()).total_seconds()),
        'verification_id': verification.id,
        'verification_code': code,
        'verification_url': verification_url,
    })


@api_view(['POST'])
@permission_classes([AllowAny])  # Allow any user to verify with code
def verify_phone_code(request):
    """
    Verify phone code and link Telegram account.
    Only the last code that was sent to a number works, and there are 5 tries.
    
    POST /api/telegram/verify-phone-code/
    
    Body:
    {
        "phone_number": "+1234567890",
        "verification_code": "123456",
        "telegram_chat_id": 123456789  # Required for linking
    }
    
    Returns:
    {
        "success": true,
        "message": "Phone verified and Telegram account linked",
        "user": {...},
        "telegram_user": {...}
    }
    """
    phone_number = request.data.get('phone_number')
    code = request.data.get('verification_code')
    if not all([phone_number, code]):
        return _error('Phone number and verification code are required')
    chat_id = _get_chat_id(request)
    if not chat_id:
        return _error('Telegram chat ID is required for linking')
    
    verification = PhoneVerification.get_current(SMSService.normalize_phone_number(str(phone_number)))
    if not verification:
        return _error('Invalid or expired verification code')
    success, message = verification.verify(str(code))
    if not success:
        return _error(message)
    
    user = verification.user
    telegram_user = TelegramAuthService.get_or_create_telegram_user(chat_id)
    telegram_user.authenticate(user)
    verification.telegram_user = telegram_user
    verification.save(update_fields=['telegram_user'])
    logger.info(f"Telegram chat {chat_id} linked to {user.email} with a phone number")
    
    return Response({
        'success': True,
        'message': 'Phone verified and Telegram account linked successfully',
        'user': {
            'id': user.id,
            'email': user.email,
            'full_name': user.full_name,
        },
        'telegram_user': {
            'chat_id': telegram_user.chat_id,
            'username': telegram_user.telegram_username,
            'full_name': telegram_user.full_name,
            'is_authenticated': telegram_user.is_authenticated,
        },
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def check_verification_code(request):
    """
    Check if a code was sent to this number, and how many tries are left. It doesn't
    say if the given code is the right one, or anyone could find it out without a limit.
    
    GET /api/telegram/check-verification-code/?phone=+1234567890&code=123456
    
    Returns:
    {
        "exists": true,
        "is_expired": false,
        "remaining_attempts": 4,
        "expires_at": "2026-01-01T12:00:00+00:00"
    }
    """
    phone_number = request.query_params.get('phone')
    if not phone_number or not request.query_params.get('code'):
        return _error('Phone number and code are required')
    
    verification = PhoneVerification.objects.filter(
        phone_number=SMSService.normalize_phone_number(phone_number),
        is_verified=False
    ).first()
    if not verification:
        return Response({'exists': False, 'is_expired': True, 'remaining_attempts': 0})
    
    return Response({
        'exists': True,
        'is_expired': verification.is_expired,
        'remaining_attempts': verification.max_attempts - verification.verification_attempts,
        'expires_at': verification.expires_at.isoformat(),
    })
