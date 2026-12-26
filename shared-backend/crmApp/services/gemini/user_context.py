"""
Who is chatting with the assistant, in which organization, and with which permissions
"""

from typing import Any, Dict

from crmApp.services.rbac_service import RBACService
from crmApp.utils.profile_context import get_telegram_profile, get_user_active_profile


def build_user_context(user, telegram_user=None) -> Dict[str, Any]:
    """
    Args:
        user: Django user object
        telegram_user: Optional TelegramUser, if they are chatting there: it can have another profile

    Raises:
        ValueError: The user has no active profile, or one that needs an organization and has none.
    """
    profile = get_telegram_profile(telegram_user) if telegram_user else get_user_active_profile(user)
    if not profile:
        raise ValueError(f"No active profile found for user {user.username}. Please create a profile first.")

    # Customers can belong to several organizations (CustomerOrganization), so they may have none here
    if not profile.organization_id and profile.profile_type != 'customer':
        raise ValueError("Profile has no organization assigned. Please assign an organization to your profile.")

    organization = profile.organization
    permissions = RBACService.get_user_permissions(user, organization) if organization else []

    return {
        'user_id': user.id,
        'organization_id': profile.organization_id,
        'role': profile.profile_type,
        'permissions': [f"{p['resource']}:{p['action']}" for p in permissions],
        'is_superuser': user.is_superuser,
        'is_staff': user.is_staff,
    }
