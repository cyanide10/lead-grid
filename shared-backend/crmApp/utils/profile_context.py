"""
Profile Context Utilities
Helper functions to get organization context based on user's active profile
"""

from typing import Optional, List

from crmApp.models import Customer, Organization, TelegramUser, User, UserOrganization, UserProfile


def owns_organization(user: User, organization_id: Optional[int]) -> bool:
    """Whether the user is an owner of the organization, whichever profile they are working with."""
    return UserOrganization.objects.filter(
        user=user,
        organization_id=organization_id,
        is_owner=True,
        is_active=True
    ).exists()


def get_user_active_profile(user: User) -> Optional[UserProfile]:
    """
    Get the profile the user is working with: their primary one,
    or if that isn't active, the first active one.
    """
    if not user or not user.is_authenticated:
        return None
    
    profiles = UserProfile.objects.filter(user=user, status='active').select_related('organization')
    return profiles.filter(is_primary=True).first() or profiles.first()


def get_telegram_profile(telegram_user: TelegramUser) -> Optional[UserProfile]:
    """
    Get the profile the user is working with in a Telegram chat: the one they chose there,
    or if they chose none or can't use it any more, the one from the apps.
    """
    if not telegram_user.is_authenticated:
        return None
    
    profile = telegram_user.selected_profile
    if profile and profile.user_id == telegram_user.user_id and profile.status == 'active':
        return profile
    return get_user_active_profile(telegram_user.user)


def get_active_profile_organization(user: User) -> Optional[Organization]:
    """
    Get the organization a vendor owns or an employee works for.
    None for customers: they see data from multiple vendor organizations.
    """
    profile = get_user_active_profile(user)
    if profile and profile.profile_type in ('vendor', 'employee'):
        return profile.organization
    return None


def get_customer_vendor_organizations(user: User) -> List[Organization]:
    """Get all vendor organizations where the user is a customer."""
    if not user or not user.is_authenticated:
        return []
    
    organization_ids = Customer.objects.filter(
        user=user,
        organizations__isnull=False
    ).values('organizations__id')
    return list(Organization.objects.filter(id__in=organization_ids))


def get_user_accessible_organizations(user: User) -> List[int]:
    """
    Get the IDs of the organizations whose data the user can access:
    - Vendor: their own organization
    - Employee: the organization they work for
    - Customer: all vendor organizations where they are a customer
    """
    profile = get_user_active_profile(user)
    if not profile:
        return []
    
    if profile.profile_type == 'customer':
        return [organization.id for organization in get_customer_vendor_organizations(user)]
    
    return [profile.organization_id] if profile.organization_id else []
