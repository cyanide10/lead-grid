"""
Telegram Bot Service
Handles all interactions with Telegram Bot API
"""
import logging
from typing import Dict, Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class TelegramService:
    """
    Service for interacting with Telegram Bot API.
    Its methods don't raise errors: they log them and return False or None.
    """
    
    TELEGRAM_API_BASE_URL = "https://api.telegram.org/bot"
    MAX_MESSAGE_LENGTH = 4096
    
    def __init__(self):
        self.bot_token = settings.TG_BOT_TOKEN
        if not self.bot_token:
            logger.warning("TG_BOT_TOKEN not configured. Telegram bot features will not be available.")
    
    def _call(self, method: str, data: Optional[Dict] = None):
        """
        Call a method of the Bot API, such as 'sendMessage'.
        
        Returns:
            Its result, or None if it failed
        """
        if not self.bot_token:
            logger.error("Telegram bot token not configured")
            return None
        
        try:
            answer = requests.post(
                f"{self.TELEGRAM_API_BASE_URL}{self.bot_token}/{method}", json=data, timeout=10
            ).json()
        except requests.exceptions.RequestException as e:
            # The text of the error has the address, and that has the bot's token
            logger.error(f"Telegram {method} failed: {type(e).__name__}")
            return None
        
        if not answer.get('ok'):
            logger.error(f"Telegram {method} failed: {answer.get('description', 'Unknown error')}")
            return None
        return answer.get('result')
    
    def send_message(
        self,
        chat_id: int,
        text: str,
        parse_mode: str = "HTML",
        reply_markup: Optional[Dict] = None,
        disable_web_page_preview: bool = True
    ) -> bool:
        """
        Send a text message to a Telegram chat.
        
        Args:
            chat_id: Telegram chat ID
            text: Message text. In HTML, Telegram refuses it if a <, > or & isn't escaped
            parse_mode: HTML or Markdown
            reply_markup: Inline keyboard markup
            disable_web_page_preview: Disable link previews
        """
        data = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": disable_web_page_preview,
        }
        if reply_markup:
            data["reply_markup"] = reply_markup
        return self._call("sendMessage", data) is not None
    
    def send_message_chunked(self, chat_id: int, text: str, max_length: int = MAX_MESSAGE_LENGTH, **kwargs) -> bool:
        """
        Send a long message, split between lines into messages that aren't too long.
        
        Returns:
            True if all of them were sent
        """
        chunks = ['']
        for line in text.split('\n'):
            if chunks[-1] and len(chunks[-1]) + len(line) + 1 > max_length:
                chunks.append('')
            chunks[-1] += line + '\n'
        return all([self.send_message(chat_id, chunk.strip(), **kwargs) for chunk in chunks])
    
    def send_typing_action(self, chat_id: int) -> bool:
        """Show that the bot is typing."""
        return self._call("sendChatAction", {"chat_id": chat_id, "action": "typing"}) is not None
    
    def send_keyboard(
        self,
        chat_id: int,
        text: str,
        keyboard: list,
        resize_keyboard: bool = True,
        one_time_keyboard: bool = False
    ) -> bool:
        """
        Send a message with buttons below the text field.
        
        Args:
            keyboard: Rows of buttons, such as [[{"text": "Option 1"}, {"text": "Option 2"}]]
        """
        return self.send_message(chat_id, text, reply_markup={
            "keyboard": keyboard,
            "resize_keyboard": resize_keyboard,
            "one_time_keyboard": one_time_keyboard
        })
    
    def send_inline_keyboard(self, chat_id: int, text: str, inline_keyboard: list) -> bool:
        """
        Send a message with buttons below it.
        
        Args:
            inline_keyboard: Rows of buttons, such as [[{"text": "Button", "callback_data": "data"}]]
        """
        return self.send_message(chat_id, text, reply_markup={"inline_keyboard": inline_keyboard})
    
    def answer_callback(self, callback_query_id: str, text: str) -> bool:
        """Confirm that a button below a message was pressed."""
        return self._call("answerCallbackQuery", {
            "callback_query_id": callback_query_id,
            "text": text
        }) is not None
    
    def edit_message(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        reply_markup: Optional[Dict] = None
    ) -> bool:
        """Change the text and buttons of a message."""
        data = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "HTML"}
        if reply_markup:
            data["reply_markup"] = reply_markup
        return self._call("editMessageText", data) is not None
    
    def delete_message(self, chat_id: int, message_id: int) -> bool:
        return self._call("deleteMessage", {"chat_id": chat_id, "message_id": message_id}) is not None
    
    def set_webhook(self, webhook_url: str) -> bool:
        """
        Set the address that Telegram sends updates to, and the secret it sends with them.
        
        Args:
            webhook_url: Full URL, with HTTPS
        """
        return self._call("setWebhook", {
            "url": webhook_url,
            "secret_token": settings.TG_WEBHOOK_SECRET
        }) is not None
    
    def get_webhook_info(self) -> Optional[Dict]:
        return self._call("getWebhookInfo")
    
    def delete_webhook(self) -> bool:
        """Delete webhook (switch to polling mode)."""
        return self._call("deleteWebhook") is not None
    
    def get_me(self) -> Optional[Dict]:
        """Get the name and username of the bot."""
        return self._call("getMe")
