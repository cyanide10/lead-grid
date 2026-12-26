"""
Telegram Authentication Service
Links Telegram accounts to CRM users
"""
import hashlib
import hmac
import logging
import secrets
import string
import time
from datetime import timedelta
from html import escape
from typing import Dict, Optional, Tuple

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from crmApp.models import TelegramUser, User, UserProfile

logger = logging.getLogger(__name__)


class TelegramAuthService:
    """
    A Telegram account can be linked to a user in four ways:
    - with a code from the web or Android app, which the user sends to the bot (create_code, use_code)
    - with their email and password, which the bot asks for (start_auth_flow, verify_password)
    - with the Telegram Login Widget on the web (is_from_login_widget)
    - with their phone number (viewsets/phone_verification.py)
    """
    
    AUTH_CODE_EXPIRY_MINUTES = 10
    LOGIN_CODE_EXPIRY = 300  # Seconds
    LOGIN_CODE_LENGTH = 6
    WIDGET_LOGIN_EXPIRY = 24 * 60 * 60  # Seconds
    
    @staticmethod
    def get_or_create_telegram_user(
        chat_id: int,
        telegram_username: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None
    ) -> TelegramUser:
        """Get or create the record of a Telegram account, and update the names in it that are given."""
        names = {
            'telegram_username': telegram_username,
            'telegram_first_name': first_name,
            'telegram_last_name': last_name,
        }
        telegram_user, created = TelegramUser.objects.get_or_create(chat_id=chat_id, defaults=names)
        changed = {
            field: name for field, name in names.items()
            if name and getattr(telegram_user, field) != name
        }
        if not created and changed:
            for field, name in changed.items():
                setattr(telegram_user, field, name)
            telegram_user.save(update_fields=list(changed))
        return telegram_user
    
    @staticmethod
    def find_user_by_email(email: str) -> Optional[User]:
        """Find an active CRM user by email, in upper or lower case."""
        return User.objects.filter(email__iexact=email, is_active=True).first()
    
    # Signing in with a code from the apps
    
    @classmethod
    def create_code(cls, profile: UserProfile) -> str:
        """Create a code (such as ABC123) that links the Telegram account that uses it to this profile."""
        code = ''.join(secrets.choice(string.ascii_uppercase) for _ in range(3))
        code += ''.join(secrets.choice(string.digits) for _ in range(3))
        cache.set(cls._get_code_key(code), profile.id, cls.LOGIN_CODE_EXPIRY)
        return code
    
    @classmethod
    def is_code(cls, text: str) -> bool:
        return len(text) == cls.LOGIN_CODE_LENGTH and text.isalnum()
    
    @classmethod
    def use_code(cls, telegram_user: TelegramUser, code: str) -> Optional[UserProfile]:
        """
        Link the Telegram account to the profile that the code is for. A code works once.
        
        Returns:
            The profile, or None if the code is wrong or has expired
        """
        key = cls._get_code_key(code)
        profile = UserProfile.objects.filter(
            id=cache.get(key), status='active', user__is_active=True
        ).select_related('user', 'organization').first()
        if profile:
            cache.delete(key)
            telegram_user.authenticate(profile.user, profile)
            logger.info(f"Telegram chat {telegram_user.chat_id} linked to {profile.user.email} with a code")
        return profile
    
    @staticmethod
    def _get_code_key(code: str) -> str:
        return f"tg_auth_code_{code.upper()}"
    
    # Signing in with the Telegram Login Widget
    
    @classmethod
    def is_from_login_widget(cls, data: Dict) -> bool:
        """
        Check that Telegram signed this data, and not too long ago.
        See https://core.telegram.org/widgets/login#checking-authorization
        """
        if not settings.TG_BOT_TOKEN:
            # Without a token as the key, anyone could sign it
            logger.error("Telegram login refused: TG_BOT_TOKEN not configured")
            return False
        
        text = '\n'.join(f"{key}={value}" for key, value in sorted(data.items()) if key != 'hash')
        key = hashlib.sha256(settings.TG_BOT_TOKEN.encode()).digest()
        signature = hmac.new(key, text.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature.encode(), str(data.get('hash')).encode()):
            logger.warning("Telegram login refused: wrong signature")
            return False
        
        return time.time() - int(data.get('auth_date', 0)) <= cls.WIDGET_LOGIN_EXPIRY
    
    # Signing in with email and password, in the chat
    
    @classmethod
    def start_auth_flow(cls, telegram_user: TelegramUser, email: str) -> Tuple[bool, str]:
        """
        Start signing in with this email address: the next message has to be the password.
        
        Returns:
            Tuple of (success, message)
        """
        user = cls.find_user_by_email(email)
        if not user:
            return False, (
                f"❌ No account found with email: {escape(email)}\n\n"
                f"Please check your email and try again, or register at the web portal first."
            )
        
        telegram_user.pending_email = email
        telegram_user.auth_code_expires_at = timezone.now() + timedelta(minutes=cls.AUTH_CODE_EXPIRY_MINUTES)
        telegram_user.conversation_state = 'waiting_for_password'
        telegram_user.save(update_fields=['pending_email', 'auth_code_expires_at', 'conversation_state'])
        
        return True, (
            f"✅ Account found!\n\n"
            f"<b>Email:</b> {escape(email)}\n"
            f"<b>Name:</b> {escape(user.full_name, quote=False)}\n\n"
            f"🔐 Please enter your password to complete authentication.\n\n"
            f"<i>For security, please send your password in the next message.</i>"
        )
    
    @classmethod
    def verify_password(cls, telegram_user: TelegramUser, password: str) -> Tuple[bool, str, Optional[User]]:
        """
        Verify password and complete authentication.
        
        Returns:
            Tuple of (success, message, user)
        """
        if not telegram_user.pending_email:
            return False, "❌ No pending authentication found. Please start with /start", None
        
        expires_at = telegram_user.auth_code_expires_at
        if not expires_at or expires_at < timezone.now():
            telegram_user.clear_auth_state()
            return False, "❌ Authentication session expired. Please start with /start", None
        
        user = cls.find_user_by_email(telegram_user.pending_email)
        if not user:
            telegram_user.clear_auth_state()
            return False, "❌ Account not found. Please start with /start", None
        
        if not user.check_password(password):
            return False, "❌ Incorrect password. Please try again or type /start to restart.", None
        
        telegram_user.authenticate(user)
        return True, (
            f"✅ <b>Authentication successful!</b>\n\n"
            f"Welcome, {escape(user.full_name, quote=False)}!\n\n"
            f"You can now use all CRM features via Telegram.\n\n"
            f"Try asking:\n"
            f"• \"Show my deals\"\n"
            f"• \"List my customers\"\n"
            f"• \"Create a new lead\"\n"
            f"• \"Show statistics\"\n\n"
            f"Type /help to see all available commands."
        ), user
    
    @staticmethod
    def logout(telegram_user: TelegramUser) -> str:
        """Unlink the Telegram account, and get the message to answer with."""
        if not telegram_user.is_authenticated:
            return "ℹ️ You're not logged in.\n\nType /start to authenticate."
        
        email = telegram_user.user.email if telegram_user.user else "Unknown"
        telegram_user.unlink()
        return f"✅ Logged out successfully.\n\nAccount: {email}\n\nType /start to authenticate again."
    
    @staticmethod
    def get_user_info(telegram_user: TelegramUser) -> str:
        """Get a message about the linked user."""
        user = telegram_user.user
        if not telegram_user.is_authenticated or not user:
            return "❌ You're not authenticated.\n\nType /start to authenticate."
        
        message = (
            f"<b>Account Information</b>\n\n"
            f"<b>Email:</b> {user.email}\n"
            f"<b>Name:</b> {escape(user.full_name, quote=False)}\n"
            f"<b>Username:</b> {escape(user.username, quote=False)}\n"
        )
        profiles = user.user_profiles.filter(status='active').select_related('organization')
        if profiles:
            message += "\n<b>Profiles:</b>\n"
        for profile in profiles:
            organization = escape(profile.organization.name, quote=False) if profile.organization else "Standalone"
            message += f"• {profile.get_profile_type_display()} @ {organization}\n"
        
        return message + f"\n<b>Telegram:</b> @{telegram_user.telegram_username or 'N/A'}"
