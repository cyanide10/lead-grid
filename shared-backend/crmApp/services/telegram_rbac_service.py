"""
Telegram RBAC Service
Provides role and permission context for Telegram bot users
"""
import logging
from html import escape
from typing import Dict, List, Optional

from crmApp.models import TelegramUser, UserProfile
from crmApp.services.rbac_service import RBACService
from crmApp.utils.profile_context import get_telegram_profile

logger = logging.getLogger(__name__)

ALL_ACTIONS = ['view', 'create', 'update', 'delete']

VENDOR_PERMISSIONS = {
    'customer': ALL_ACTIONS,
    'deal': ALL_ACTIONS,
    'lead': ALL_ACTIONS,
    'employee': ALL_ACTIONS,
    'issue': ALL_ACTIONS,
    'order': ALL_ACTIONS,
    'payment': ALL_ACTIONS,
    'activity': ALL_ACTIONS,
    'message': ALL_ACTIONS,
    'pipeline': ALL_ACTIONS,
    'analytics': ['view'],
}

CUSTOMER_PERMISSIONS = {
    'issue': ['view', 'create'],
    'order': ['view'],
    'payment': ['view'],
    'message': ['view', 'create'],
}


class TelegramRBACService:
    """
    What Telegram users can do, to show them. The assistant itself checks
    permissions with RBACService (see services/gemini/tools/base.py).
    """
    
    @staticmethod
    def get_user_permissions(telegram_user: TelegramUser) -> Dict[str, List[str]]:
        """
        Get what the user can do with their current profile, by resource.
        Reading is called 'view' here: {'customer': ['view', 'create', 'update'], 'deal': ['view']}
        """
        profile = get_telegram_profile(telegram_user)
        if not profile:
            return {}
        if profile.profile_type == 'customer':
            return CUSTOMER_PERMISSIONS
        if not profile.organization:
            return {}
        if profile.profile_type == 'vendor':
            return VENDOR_PERMISSIONS
        
        permissions = {}
        for permission in RBACService.get_role_permissions(profile.user, profile.organization):
            action = 'view' if permission.action == 'read' else permission.action
            permissions.setdefault(permission.resource, []).append(action)
        return permissions
    
    @staticmethod
    def check_permission(telegram_user: TelegramUser, resource: str, action: str) -> bool:
        """
        Check if a Telegram user has permission to perform an action on a resource.
        
        Args:
            telegram_user: TelegramUser instance
            resource: Resource type (e.g., 'customer', 'deal')
            action: Action type (e.g., 'view', 'create', 'update', 'delete')
        """
        return action in TelegramRBACService.get_user_permissions(telegram_user).get(resource, [])
    
    @staticmethod
    def get_permission_summary(telegram_user: TelegramUser) -> str:
        """Get a formatted summary of user's permissions for display in Telegram."""
        if not telegram_user.is_authenticated or not telegram_user.user:
            return "❌ Not authenticated"
        
        profile = get_telegram_profile(telegram_user)
        if not profile:
            return "❌ No active profile found"
        
        organization = escape(profile.organization.name, quote=False) if profile.organization else "Standalone"
        summary = f"<b>Profile:</b> {profile.get_profile_type_display()}\n"
        summary += f"<b>Organization:</b> {organization}\n\n"
        summary += "<b>Permissions:</b>\n"
        
        permissions = TelegramRBACService.get_user_permissions(telegram_user)
        for resource, actions in sorted(permissions.items()):
            summary += f"• <b>{resource.title()}:</b> {', '.join(sorted(actions))}\n"
        if not permissions:
            summary += "• No permissions assigned\n"
        return summary
    
    @staticmethod
    def switch_profile(telegram_user: TelegramUser, profile_id: int) -> Optional[UserProfile]:
        """
        Switch the chat to another of the user's active profiles, and start a new conversation.
        
        Returns:
            The profile, or None if the user has no such profile
        """
        profile = UserProfile.objects.filter(
            id=profile_id,
            user=telegram_user.user,
            status='active'
        ).select_related('organization').first()
        if profile:
            telegram_user.selected_profile = profile
            telegram_user.save(update_fields=['selected_profile'])
            telegram_user.clear_conversation_history()
            logger.info(f"Telegram chat {telegram_user.chat_id} switched to profile {profile_id}")
        return profile
