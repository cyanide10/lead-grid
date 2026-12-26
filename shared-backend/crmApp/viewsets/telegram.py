"""
Endpoints of the Telegram bot.
Telegram sends the messages of users to the webhook, and telegram_commands.py answers them.
"""
import json
import logging

from django.conf import settings
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser

from crmApp.services.telegram_auth_service import TelegramAuthService
from crmApp.services.telegram_service import TelegramService
from crmApp.utils.telegram_utils import parse_telegram_update
from crmApp.viewsets.telegram_commands import TelegramBot

logger = logging.getLogger(__name__)


@api_view(['POST'])
@permission_classes([AllowAny])
def telegram_webhook(request):
    """
    Webhook endpoint for receiving Telegram updates.
    Answers private messages, and ignores everything else.
    """
    secret = request.headers.get('X-Telegram-Bot-Api-Secret-Token', '')
    if not settings.TG_WEBHOOK_SECRET or not constant_time_compare(secret, settings.TG_WEBHOOK_SECRET):
        logger.warning("Refused a Telegram update with a wrong secret. Was the webhook set without one?")
        return JsonResponse({'ok': False, 'error': 'Invalid secret'}, status=403)
    
    try:
        update = json.loads(request.body)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in webhook: {str(e)}")
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)
    
    try:
        _handle_update(update)
    except Exception as e:
        # Still answer with 200, or Telegram would send the update again and again
        logger.error(f"Error processing Telegram webhook: {str(e)}", exc_info=True)
    return JsonResponse({'ok': True})


def _handle_update(update):
    message = parse_telegram_update(update)
    if not message:
        return
    
    chat_id = message['chat_id']
    if message['type'] == 'callback_query':
        # The bot sends no buttons yet
        telegram_service = TelegramService()
        telegram_service.answer_callback(message['callback_query_id'], 'Processing...')
        telegram_service.send_message(chat_id, f"Received: {message['data']}")
    elif message['chat_type'] == 'private':
        sender = message['from_user']
        telegram_user = TelegramAuthService.get_or_create_telegram_user(
            chat_id=chat_id,
            telegram_username=sender['username'],
            first_name=sender['first_name'],
            last_name=sender['last_name']
        )
        telegram_user.update_last_activity()
        TelegramBot(telegram_user).handle_message(message)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def telegram_webhook_info(request):
    """
    Get current webhook information. Only for administrators.
    """
    webhook_info = TelegramService().get_webhook_info()
    if webhook_info is None:
        return JsonResponse({'ok': False, 'error': 'Failed to get webhook info'}, status=500)
    return JsonResponse({'ok': True, 'webhook_info': webhook_info})


@api_view(['POST'])
@permission_classes([IsAdminUser])
def telegram_set_webhook(request):
    """
    Set webhook URL for Telegram bot. Only for administrators.
    """
    webhook_url = request.data.get('webhook_url')
    if not webhook_url:
        return JsonResponse({'ok': False, 'error': 'webhook_url is required'}, status=400)
    if not TelegramService().set_webhook(webhook_url):
        return JsonResponse({'ok': False, 'error': 'Failed to set webhook'}, status=500)
    return JsonResponse({'ok': True, 'message': f'Webhook set to: {webhook_url}'})


@api_view(['GET'])
@permission_classes([AllowAny])
def telegram_bot_info(request):
    """
    Get bot information.
    """
    bot_info = TelegramService().get_me()
    if bot_info is None:
        return JsonResponse({'ok': False, 'error': 'Failed to get bot info'}, status=500)
    return JsonResponse({'ok': True, 'bot_info': bot_info})
