"""
Permission checking utilities for RBAC
"""

from functools import cached_property

from crmApp.models import Permission, UserProfile
from crmApp.services.rbac_service import RBACService


class PermissionChecker:
    """
    What a user can do in an organization, for the apps to show or hide things.
    The API itself checks permissions with RBACService. There, administrators
    may do everything.
    
    Usage:
        checker = PermissionChecker(user, organization)
        if checker.has_permission('customer', 'create'):
            # Allow action
        
        if checker.has_any_permission(['customer.create', 'customer.update']):
            # Allow action
    """
    
    def __init__(self, user, organization):
        self.user = user
        self.organization = organization
    
    @cached_property
    def _permissions(self):
        """The user's permissions, as 'resource.action'"""
        if not self.organization:
            return set()
        
        if self.is_owner():
            permissions = Permission.objects.filter(organization=self.organization)
        else:
            permissions = RBACService.get_role_permissions(self.user, self.organization)
        return {f"{resource}.{action}" for resource, action in permissions.values_list('resource', 'action')}
    
    def has_permission(self, resource, action):
        """
        Check if user has a specific permission.
        
        Args:
            resource (str): Resource name (e.g., 'customer', 'deal', 'lead')
            action (str): Action name (e.g., 'create', 'read', 'update', 'delete')
        """
        return f"{resource}.{action}" in self._permissions
    
    def has_any_permission(self, permission_list):
        """Check if user has any of these permissions, e.g. ['customer.create', 'customer.update']"""
        return any(permission in self._permissions for permission in permission_list)
    
    def has_all_permissions(self, permission_list):
        """Check if user has all of these permissions, e.g. ['customer.create', 'customer.read']"""
        return all(permission in self._permissions for permission in permission_list)
    
    def get_all_permissions(self):
        """Get all permissions the user has"""
        return sorted(self._permissions)
    
    def is_owner(self):
        """Check if user is vendor (owner) of the organization"""
        return UserProfile.objects.filter(
            user=self.user,
            organization=self.organization,
            profile_type='vendor',
            status='active'
        ).exists()


def check_permission(user, organization, resource, action):
    """
    Convenience function to check a single permission.
    
    Usage:
        if check_permission(request.user, organization, 'customer', 'create'):
            # Allow action
    """
    return PermissionChecker(user, organization).has_permission(resource, action)
