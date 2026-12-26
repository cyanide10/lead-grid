"""
RBAC Service for permission checking and role management
"""

from typing import List, Optional, Set

from crmApp.models import Employee, Organization, Permission, Role, User, UserProfile, UserRole

# What roles can allow in a new organization, by resource and action.
# 'lead' and 'deal' are missing, so employees can't change those (see docs/known-issues.md).
DEFAULT_PERMISSIONS = {
    'customer': {
        'read': 'View customers',
        'create': 'Create customers',
        'update': 'Update customers',
        'delete': 'Delete customers',
    },
    'activity': {
        'read': 'View activities',
        'create': 'Create activities',
        'update': 'Update activities',
        'delete': 'Delete activities',
    },
    'employee': {
        'read': 'View team members',
        'create': 'Invite team members',
        'update': 'Update team members',
        'delete': 'Remove team members',
    },
    'order': {
        'read': 'View orders',
        'create': 'Create orders',
        'update': 'Update orders',
        'delete': 'Delete orders',
    },
    'payment': {
        'read': 'View payments',
        'create': 'Create payments',
        'update': 'Update payments',
        'delete': 'Delete payments',
    },
    'vendor': {
        'read': 'View vendors',
        'create': 'Create vendors',
        'update': 'Update vendors',
        'delete': 'Delete vendors',
    },
    'issue': {
        'read': 'View issues',
        'create': 'Create issues',
        'update': 'Update issues',
        'delete': 'Delete issues',
    },
    'analytics': {
        'read': 'View analytics and reports',
    },
    'settings': {
        'read': 'View settings',
        'update': 'Update settings',
    },
    'role': {
        'read': 'View roles',
        'create': 'Create roles',
        'update': 'Update roles',
        'delete': 'Delete roles',
    },
}


class RBACService:
    """
    What users may do in an organization:
    - Superusers and staff: everything, in every organization
    - Vendors: everything in their organization
    - Employees: what their roles allow
    - Customers: nothing (they only get at their own data)
    """
    
    @classmethod
    def check_permission(
        cls,
        user: User,
        organization: Organization,
        resource: str,
        action: str
    ) -> bool:
        """
        Check if user has permission for resource:action in organization.
        
        Args:
            user: User instance
            organization: Organization instance
            resource: Resource name (e.g., 'customer', 'deal', 'lead')
            action: Action name (e.g., 'create', 'read', 'update', 'delete')
        """
        if cls._may_do_everything(user, organization):
            return True
        
        return cls.get_role_permissions(user, organization).filter(
            resource=resource,
            action=action
        ).exists()
    
    @classmethod
    def get_user_permissions(cls, user: User, organization: Organization) -> List[dict]:
        """Get all permissions for a user in an organization, as dictionaries."""
        if cls._may_do_everything(user, organization):
            permissions = Permission.objects.filter(organization=organization)
        else:
            permissions = cls.get_role_permissions(user, organization)
        
        return list(permissions.values('id', 'resource', 'action', 'description'))
    
    @classmethod
    def _may_do_everything(cls, user, organization) -> bool:
        return user.is_administrator or cls._has_active_profile(user, organization, 'vendor')
    
    @staticmethod
    def _has_active_profile(user, organization, profile_type) -> bool:
        return UserProfile.objects.filter(
            user=user,
            organization=organization,
            profile_type=profile_type,
            status='active'
        ).exists()
    
    @classmethod
    def get_role_permissions(cls, user: User, organization: Organization):
        """
        Get what a user's active roles as an employee allow (a queryset of Permission).
        Nothing, unless they have both an active employee profile and an active employee record.
        """
        if not (
            cls._has_active_profile(user, organization, 'employee')
            and Employee.objects.filter(user=user, organization=organization, status='active').exists()
        ):
            return Permission.objects.none()
        
        return Permission.objects.filter(
            organization=organization,
            role_permissions__role__in=Role.objects.filter(
                id__in=cls.get_role_ids(user, organization),
                organization=organization,
                is_active=True
            )
        ).distinct()
    
    @classmethod
    def get_user_roles(cls, user: User, organization: Organization) -> List[Role]:
        """Get all roles assigned to a user in an organization."""
        return list(Role.objects.filter(id__in=cls.get_role_ids(user, organization)))
    
    @staticmethod
    def get_role_ids(user: User, organization: Organization) -> Set[int]:
        """Get the IDs of the user's primary role (Employee.role) and additional roles (UserRole)."""
        primary_role = Employee.objects.filter(
            user=user,
            organization=organization,
            status='active',
            role__isnull=False
        ).values_list('role_id', flat=True)
        
        additional_roles = UserRole.objects.filter(
            user=user,
            organization=organization,
            is_active=True
        ).values_list('role_id', flat=True)
        
        return {*primary_role, *additional_roles}
    
    @staticmethod
    def assign_role_to_user(
        user: User,
        role: Role,
        organization: Organization,
        assigned_by: Optional[User] = None
    ) -> UserRole:
        """
        Assign a role to a user in an organization.
        
        Args:
            user: User to assign role to
            role: Role to assign
            organization: Organization context
            assigned_by: User who is assigning the role (optional)
            
        Returns:
            UserRole instance
        """
        user_role, created = UserRole.objects.get_or_create(
            user=user,
            role=role,
            organization=organization,
            defaults={
                'is_active': True,
                'assigned_by': assigned_by
            }
        )
        
        if not created and not user_role.is_active:
            user_role.is_active = True
            user_role.assigned_by = assigned_by
            user_role.save(update_fields=['is_active', 'assigned_by'])
        
        return user_role
    
    @staticmethod
    def remove_role_from_user(
        user: User,
        role: Role,
        organization: Organization
    ) -> bool:
        """
        Remove a role from a user in an organization.
        
        Args:
            user: User to remove role from
            role: Role to remove
            organization: Organization context
            
        Returns:
            bool: True if role was removed, False otherwise
        """
        deleted_count, _ = UserRole.objects.filter(
            user=user,
            role=role,
            organization=organization
        ).delete()
        
        return deleted_count > 0
    
    @staticmethod
    def create_role_with_permissions(
        organization: Organization,
        name: str,
        permission_ids: List[int],
        description: Optional[str] = None,
        slug: Optional[str] = None
    ) -> Role:
        """
        Create a role and assign permissions to it.
        
        Args:
            organization: Organization instance
            name: Role name
            permission_ids: List of permission IDs to assign
            description: Role description (optional)
            slug: Role slug (optional, auto-generated if not provided)
            
        Returns:
            Role instance with permissions assigned
        """
        from django.utils.text import slugify
        from crmApp.models import RolePermission
        
        # Generate slug if not provided
        if not slug:
            slug = slugify(name)
        
        # Create role
        role = Role.objects.create(
            organization=organization,
            name=name,
            slug=slug,
            description=description,
            is_system_role=False,
            is_active=True
        )
        
        # Assign permissions
        if permission_ids:
            permissions = Permission.objects.filter(
                id__in=permission_ids,
                organization=organization
            )
            
            for permission in permissions:
                RolePermission.objects.create(
                    role=role,
                    permission=permission
                )
        
        return role
    
    @staticmethod
    def create_default_permissions(organization: Organization) -> None:
        """Create the permissions that the roles of a new organization can have."""
        Permission.objects.bulk_create(
            [
                Permission(organization=organization, resource=resource, action=action, description=description)
                for resource, actions in DEFAULT_PERMISSIONS.items()
                for action, description in actions.items()
            ],
            ignore_conflicts=True
        )
    
    @staticmethod
    def get_available_resources(organization: Organization) -> List[str]:
        """
        Get all unique resources that have permissions in an organization.
        
        Args:
            organization: Organization instance
            
        Returns:
            List of unique resource names
        """
        resources = Permission.objects.filter(
            organization=organization
        ).values_list('resource', flat=True).distinct().order_by('resource')
        
        return list(resources)
    
    @staticmethod
    def get_available_actions(
        organization: Organization,
        resource: Optional[str] = None
    ) -> List[str]:
        """
        Get all unique actions available in an organization.
        Optionally filter by resource.
        
        Args:
            organization: Organization instance
            resource: Resource name to filter by (optional)
            
        Returns:
            List of unique action names
        """
        query = Permission.objects.filter(organization=organization)
        
        if resource:
            query = query.filter(resource=resource)
        
        actions = query.values_list('action', flat=True).distinct().order_by('action')
        
        return list(actions)
