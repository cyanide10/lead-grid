"""
The Telegram bot: what it answers to messages and commands
"""
import logging
from html import escape
from typing import Any, Dict

from asgiref.sync import async_to_sync

from crmApp.models import TelegramUser
from crmApp.services.gemini_service import GeminiService
from crmApp.services.telegram_auth_service import TelegramAuthService
from crmApp.services.telegram_rbac_service import TelegramRBACService
from crmApp.services.telegram_service import TelegramService
from crmApp.utils.profile_context import get_telegram_profile
from crmApp.utils.telegram_features import create_features_message, create_quick_actions_message
from crmApp.utils.telegram_utils import (
    create_command_help_message,
    extract_email,
    format_crm_response_for_telegram,
    is_valid_email,
)

logger = logging.getLogger(__name__)

PROFILE_ICONS = {'vendor': '💼', 'employee': '👔', 'customer': '🛒'}


class TelegramBot:
    """
    Answers the messages of one chat. Signed-in users talk with the AI assistant,
    others are asked for their email address and password.
    """
    
    def __init__(self, telegram_user: TelegramUser):
        self.telegram_user = telegram_user
        self.chat_id = telegram_user.chat_id
        self.telegram = TelegramService()
    
    def reply(self, text: str):
        self.telegram.send_message(self.chat_id, text)
    
    def handle_message(self, message: Dict[str, Any]):
        """
        Args:
            message: What parse_telegram_update returned
        """
        if message['is_command']:
            self.handle_command(message['command'], message['command_args'])
        elif self.telegram_user.is_authenticated:
            self.ask_assistant(message['text'])
        else:
            self.continue_sign_in(message['text'], message['message_id'])
    
    def handle_command(self, command: str, args: list):
        self.telegram_user.last_command_used = command[:50]
        self.telegram_user.save(update_fields=['last_command_used'])
        
        if command not in self.commands:
            self.reply(f"❓ Unknown command: /{escape(command)}\n\nType /help to see available commands.")
        elif command in self.commands_for_users and not self.telegram_user.is_authenticated:
            self.reply("🔐 Please authenticate first with /start")
        else:
            self.commands[command](self, args)
    
    # Signing in
    
    def start(self, args: list):
        """Sign in with the code from the web or Android app, or else start with the email address."""
        if args and TelegramAuthService.is_code(args[0]):
            self._use_code(args[0])
        elif self.telegram_user.is_authenticated:
            self.reply(
                f"👋 Welcome back, {self._get_user_name()}!\n\n"
                f"You're already authenticated.\n\n"
                f"Ask me anything about your CRM data, or type /help for commands."
            )
        else:
            self._wait_for_email()
            self.reply(
                "👋 <b>Welcome to CRM Telegram Bot!</b>\n\n"
                "I'm your AI-powered CRM assistant. I can help you:\n"
                "• View and manage deals\n"
                "• Track customers and leads\n"
                "• Create support issues\n"
                "• View analytics and statistics\n"
                "• And much more!\n\n"
                "🔐 <b>To get started, please authenticate:</b>\n\n"
                "Send me your CRM account email address.\n\n"
                "<i>Example: john@company.com</i>"
            )
    
    def _use_code(self, code: str):
        if not TelegramAuthService.use_code(self.telegram_user, code):
            self.reply(
                "❌ <b>Invalid or expired code</b>\n\n"
                "The authentication code has expired (valid for 5 minutes).\n\n"
                "Please generate a new code from the CRM app."
            )
            return
        
        self.reply(
            f"✅ <b>Authenticated successfully!</b>\n\n"
            f"<b>Welcome, {self._get_user_name()}!</b>\n\n"
            f"{TelegramRBACService.get_permission_summary(self.telegram_user)}\n\n"
            f"You can now use all CRM features via Telegram!\n\n"
            f"Try asking:\n"
            f"• \"Show my deals\"\n"
            f"• \"List my customers\"\n"
            f"• \"Create a new lead\"\n"
            f"• \"Show statistics\"\n\n"
            f"Type /help to see all available commands."
        )
    
    def login(self, args: list):
        if self.telegram_user.is_authenticated:
            self.reply(
                f"ℹ️ You're already logged in as {self.telegram_user.user.email}\n\n"
                f"Type /logout to logout first."
            )
        elif not args:
            self._wait_for_email()
            self.reply(
                "🔐 Please send your CRM account email address.\n\n<i>Example: /login john@company.com</i>"
            )
        elif is_valid_email(args[0]):
            success, message = TelegramAuthService.start_auth_flow(self.telegram_user, args[0])
            self.reply(message)
        else:
            self.reply(
                f"❌ Invalid email format: {escape(args[0])}\n\nPlease provide a valid email address."
            )
    
    def continue_sign_in(self, text: str, message_id: int):
        """Take the message for the email address or the password, whichever the bot asked for."""
        state = self.telegram_user.conversation_state
        
        if state == 'waiting_for_email':
            email = extract_email(text) or text.strip()
            if not is_valid_email(email):
                self.reply(
                    "❌ Invalid email format.\n\nPlease send a valid email address.\n\n"
                    "<i>Example: john@company.com</i>"
                )
                return
            success, message = TelegramAuthService.start_auth_flow(self.telegram_user, email)
            self.reply(message)
        
        elif state == 'waiting_for_password':
            password = text.strip()
            if not password:
                self.reply("❌ Password cannot be empty.\n\nPlease send your password.")
                return
            self.telegram.send_typing_action(self.chat_id)
            success, message, user = TelegramAuthService.verify_password(self.telegram_user, password)
            self.reply(message)
            self.telegram.delete_message(self.chat_id, message_id)  # It has the password
        
        else:
            self.reply("🔐 You need to authenticate first.\n\nType /start to begin authentication.")
    
    def _wait_for_email(self):
        self.telegram_user.conversation_state = 'waiting_for_email'
        self.telegram_user.save(update_fields=['conversation_state'])
    
    def logout(self, args: list):
        self.reply(TelegramAuthService.logout(self.telegram_user))
    
    # The user and their profiles
    
    def _get_user_name(self) -> str:
        return escape(self.telegram_user.user.full_name, quote=False)
    
    def show_account(self, args: list):
        self.reply(TelegramAuthService.get_user_info(self.telegram_user))
    
    def show_permissions(self, args: list):
        self.reply(
            f"<b>🔐 Your Permissions</b>\n\n"
            f"{TelegramRBACService.get_permission_summary(self.telegram_user)}\n\n"
            f"<i>Permissions are synced with your web/app profile.</i>\n"
            f"Use /switch to change profiles."
        )
    
    def show_profiles(self, args: list):
        profiles = self.telegram_user.user.user_profiles.filter(
            status='active'
        ).select_related('organization').order_by('-is_primary', 'profile_type')
        if not profiles:
            self.reply("❌ You don't have any active profiles.")
            return
        
        current_profile = get_telegram_profile(self.telegram_user)
        lines = ["<b>👤 Your Profiles</b>\n"]
        for number, profile in enumerate(profiles, 1):
            organization = profile.organization
            badges = []
            if profile.is_primary:
                badges.append("⭐ Primary")
            if profile == current_profile:
                badges.append("✅ Active")
            
            line = f"{number}. {PROFILE_ICONS[profile.profile_type]} <b>{profile.profile_type.title()}</b>"
            line += f" at <i>{escape(organization.name, quote=False)}</i>" if organization else " <i>(No organization)</i>"
            line += f" [{', '.join(badges)}]" if badges else ""
            line += f"\n   <code>ID: {profile.id}</code>"
            line += f" | <code>Org: {organization.id}</code>" if organization else ""
            lines.append(line)
        lines.append("\n<i>💡 Use /switch &lt;profile_id&gt; to change your active profile</i>")
        lines.append("<i>Example: /switch 43</i>")
        self.reply("\n".join(lines))
    
    def switch_profile(self, args: list):
        if not args:
            self.reply(
                "❌ Please provide a profile ID.\n\n"
                "<i>Usage: /switch &lt;profile_id&gt;</i>\n"
                "<i>Use /profiles to see available profiles</i>"
            )
            return
        try:
            profile_id = int(args[0])
        except ValueError:
            self.reply(f"❌ Invalid profile ID: {escape(args[0])}\n\n<i>Profile ID must be a number</i>")
            return
        
        profile = TelegramRBACService.switch_profile(self.telegram_user, profile_id)
        if not profile:
            self.reply(
                f"❌ Profile ID {profile_id} not found or not accessible.\n\n"
                f"<i>Use /profiles to see available profiles</i>"
            )
            return
        
        organization = profile.organization
        place = f" at <b>{escape(organization.name, quote=False)}</b>" if organization else " (No organization)"
        organization_id = f"\n<code>Organization ID: {organization.id}</code>" if organization else ""
        self.reply(
            f"✅ <b>Profile switched successfully!</b>\n\n"
            f"{PROFILE_ICONS[profile.profile_type]} <b>{profile.profile_type.title()}</b>{place}\n"
            f"<code>Profile ID: {profile.id}</code>{organization_id}\n\n"
            f"<i>All new data (leads, customers, deals) will now be linked to this organization.</i>\n\n"
            f"💡 <i>Your conversation history has been cleared for a fresh start.</i>"
        )
    
    # Help
    
    def show_help(self, args: list):
        self.reply(create_command_help_message())
    
    def show_features(self, args: list):
        self.reply(create_features_message(self._get_profile_type()))
    
    def show_actions(self, args: list):
        self.reply(create_quick_actions_message(self._get_profile_type()))
    
    def _get_profile_type(self):
        profile = get_telegram_profile(self.telegram_user)
        return profile.profile_type if profile else None
    
    # The assistant
    
    def clear_conversation(self, args: list):
        self.telegram_user.clear_conversation_history()
        self.reply("✅ Conversation history cleared.\n\nYou can start a fresh conversation now.")
    
    def ask_assistant(self, text: str):
        """Answer with the AI assistant, which acts as the user, with the profile they chose here."""
        user = self.telegram_user.user
        if not user or not user.is_active:
            self.reply("❌ Authentication error. Please /logout and /start again.")
            return
        
        self.telegram.send_typing_action(self.chat_id)
        try:
            answer = async_to_sync(self._get_answer)(text, user)
        except Exception as e:
            logger.error(f"Error processing Gemini request: {str(e)}", exc_info=True)
            self.reply(
                "❌ Sorry, I encountered an error processing your request.\n\n"
                "Please try again or contact support."
            )
            return
        self.telegram.send_message_chunked(self.chat_id, format_crm_response_for_telegram(answer))
        self.telegram_user.add_to_conversation_history(('user', text), ('assistant', answer))
    
    async def _get_answer(self, text: str, user) -> str:
        return ''.join([piece async for piece in GeminiService().chat_stream(
            message=text,
            user=user,
            conversation_history=(self.telegram_user.conversation_history or [])[-10:],
            telegram_user=self.telegram_user
        )])
    
    commands = {
        'start': start,
        'login': login,
        'logout': logout,
        'me': show_account,
        'profiles': show_profiles,
        'switch': switch_profile,
        'permissions': show_permissions,
        'help': show_help,
        'features': show_features,
        'actions': show_actions,
        'clear': clear_conversation,
    }
    commands_for_users = ('profiles', 'switch', 'permissions')


def check_permission_and_notify(
    telegram_user: TelegramUser,
    telegram_service: TelegramService,
    resource: str,
    action: str,
    silent: bool = False
) -> bool:
    """
    Check if user has permission and optionally send notification if denied.
    
    Args:
        telegram_user: TelegramUser instance
        telegram_service: TelegramService instance
        resource: Resource type (e.g., 'customer', 'deal')
        action: Action type (e.g., 'view', 'create', 'update', 'delete')
        silent: If True, don't send notification on denial
        
    Returns:
        True if user has permission, False otherwise
    """
    has_permission = TelegramRBACService.check_permission(telegram_user, resource, action)
    
    if not has_permission and not silent:
        chat_id = telegram_user.chat_id
        
        profile = get_telegram_profile(telegram_user)
        profile_type = profile.get_profile_type_display() if profile else "Unknown"
        
        message = (
            f"❌ <b>Permission Denied</b>\n\n"
            f"You don't have permission to <b>{action}</b> <b>{resource}</b> resources.\n\n"
            f"<b>Your current profile:</b> {profile_type}\n\n"
            f"To view your permissions, use /permissions\n"
            f"To switch profiles, use /switch"
        )
        
        telegram_service.send_message(chat_id, message)
    
    return has_permission


def create_command_help_message_with_rbac() -> str:
    """
    Create help message with RBAC-aware command list.
    """
    return (
        "<b>🤖 Available Commands</b>\n\n"
        "<b>Authentication:</b>\n"
        "/start - Start authentication\n"
        "/login - Login with email\n"
        "/logout - Logout\n"
        "/me - Show account info\n\n"
        "<b>Profile & Permissions:</b>\n"
        "/profiles - List your profiles\n"
        "/switch - Switch to another profile\n"
        "/permissions - Show your permissions\n\n"
        "<b>CRM Operations:</b>\n"
        "/help - Show this help message\n"
        "/features - List available features\n"
        "/actions - Quick action shortcuts\n"
        "/clear - Clear conversation history\n\n"
        "<b>💡 Pro Tip:</b> Just chat naturally!\n"
        "Ask me questions like:\n"
        "• \"Show my deals\"\n"
        "• \"Create a new customer\"\n"
        "• \"What are my pending issues?\"\n"
        "• \"Show this week's statistics\"\n\n"
        "<i>Your permissions are synced with your web/app profile.</i>"
    )
