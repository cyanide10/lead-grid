"""
Permission-related mixins for ViewSets.
"""

from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS

from crmApp.services import RBACService
from crmApp.utils.profile_context import get_user_active_profile


class PermissionCheckMixin:
    """
    Mixin to provide common permission checking methods for ViewSets.
    """
    
    def get_organization_from_request(self, request, instance=None):
        """
        Get the organization of the user's active profile,
        or if it has none (customers), the instance's.
        
        Args:
            request: The request object
            instance: Optional model instance to get organization from
            
        Returns:
            Organization instance or None
        """
        profile = get_user_active_profile(request.user)
        if profile and profile.organization:
            return profile.organization
        return getattr(instance, 'organization', None)
    
    def is_customer(self):
        """Whether the user is working with their customer profile"""
        profile = get_user_active_profile(self.request.user)
        return bool(profile) and profile.profile_type == 'customer'
    
    def check_permission(self, request, resource, action, organization=None):
        """
        Check if user has permission for a resource and action. Customers never have it:
        what they can do with their own records is up to the viewsets.
        
        Args:
            request: The request object
            resource: Resource name (e.g., 'customer', 'deal')
            action: Action name (e.g., 'create', 'update', 'delete')
            organization: Whose records it's about. That of the user's active profile if not provided
            
        Raises:
            PermissionDenied: If permission is not granted
        """
        organization = organization or self.get_organization_from_request(request)
        if not organization:
            raise PermissionDenied('Organization is required. Please ensure you have an active profile.')
        if not RBACService.check_permission(request.user, organization, resource, action):
            raise PermissionDenied(f'Permission denied. Required: {resource}:{action}')
    
    def check_customer_permission(self, request, instance, action='update'):
        """
        Check if customer can perform action on their own resource.
        
        Args:
            request: The request object
            instance: Model instance
            action: Action being performed
            
        Raises:
            PermissionDenied: If customer doesn't own the resource
        """
        active_profile = get_user_active_profile(request.user)
        if active_profile and active_profile.profile_type == 'customer':
            # Check if customer owns the resource
            if hasattr(instance, 'raised_by_customer') and instance.raised_by_customer:
                if instance.raised_by_customer.user != request.user:
                    raise PermissionDenied(
                        f'Permission denied. You can only {action} resources you created.'
                    )
            elif hasattr(instance, 'user') and instance.user != request.user:
                raise PermissionDenied(
                    f'Permission denied. You can only {action} your own resources.'
                )


class ResourcePermissionMixin(PermissionCheckMixin):
    """
    Lets users only create, change or delete records if they have the permission for it in
    the organization: 'create', 'delete', and 'update' for everything else that isn't read-only.
    
    Goes before ModelViewSet in the list of base classes.
    """
    resource = None  # For example 'lead'
    unchecked_actions = ()  # Actions that check permissions themselves
    
    def get_required_permission(self):
        """What the current action needs, or None"""
        if self.request.method in SAFE_METHODS or self.action in self.unchecked_actions:
            return None
        return {'create': 'create', 'destroy': 'delete'}.get(self.action, 'update')
    
    def get_own_organization(self):
        """The organization that the user is working with, where new records are created"""
        return self.get_organization_from_request(self.request)
    
    def get_object_organization(self, obj):
        """The organization that a record belongs to"""
        return obj.organization
    
    def check_permissions(self, request):
        super().check_permissions(request)
        if self.action and not self.detail:  # No action means that the method isn't allowed
            self._check_required_permission(self.get_own_organization)
    
    def check_object_permissions(self, request, obj):
        # Called by get_object()
        super().check_object_permissions(request, obj)
        self._check_required_permission(lambda: self.get_object_organization(obj))
    
    def _check_required_permission(self, get_organization):
        permission = self.get_required_permission()
        if permission:
            self.check_permission(self.request, self.resource, permission, get_organization())
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.action == 'create':
            context['organization'] = self.get_own_organization()  # For SameOrganizationMixin
        return context
    
    def check_requested_organization(self, organization):
        """For records whose organization is in the request: it has to be the user's own."""
        requested = self.request.data.get('organization')
        if requested and str(requested) != str(organization.id):
            raise ValidationError({
                'organization': 'Organization ID mismatch. '
                                f'You can only create {self.resource}s for your own organization.'
            })
