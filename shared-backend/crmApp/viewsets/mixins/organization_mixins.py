"""
Organization-related mixins for ViewSets.
"""

from crmApp.utils.profile_context import (
    get_active_profile_organization,
    get_user_accessible_organizations,
    get_user_active_profile,
)


class OrganizationFilterMixin:
    """
    Mixin to filter querysets based on user's accessible organizations.
    """
    visible_to_customers = False  # Whether customers see the records of the organizations they buy from
    
    def get_accessible_organization_ids(self, user):
        """
        Get list of organization IDs accessible to the user.
        
        Args:
            user: User instance
            
        Returns:
            List of organization IDs
        """
        if self.visible_to_customers:
            return get_user_accessible_organizations(user)
        organization = get_active_profile_organization(user)
        return [organization.id] if organization else []
    
    def filter_by_organization(self, queryset, request):
        """
        Filter queryset by user's accessible organizations and query parameters.
        
        Args:
            queryset: Base queryset
            request: Request object
            
        Returns:
            Filtered queryset
        """
        # Filter by accessible organizations
        accessible_org_ids = self.get_accessible_organization_ids(request.user)
        
        if not accessible_org_ids:
            return queryset.model.objects.none()
        
        if hasattr(queryset.model, 'organization'):
            queryset = queryset.filter(organization_id__in=accessible_org_ids)
        
        # Filter by organization query parameter
        org_id = request.query_params.get('organization')
        if org_id:
            try:
                queryset = queryset.filter(organization_id=int(org_id))
            except (ValueError, TypeError):
                pass  # Invalid org_id, skip this filter
        
        return queryset
    
    def filter_customer_profile(self, queryset, request):
        """
        Apply special filtering for customer profiles.
        
        Args:
            queryset: Base queryset
            request: Request object
            
        Returns:
            Filtered queryset
        """
        profile = get_user_active_profile(request.user)
        if profile and profile.profile_type == 'customer':
            # Customers can only see their own records
            if hasattr(queryset.model, 'user'):
                queryset = queryset.filter(user=request.user)
            elif hasattr(queryset.model, 'raised_by_customer'):
                queryset = queryset.filter(raised_by_customer__user=request.user)
        
        return queryset


class MembershipMixin:
    """
    The organizations the user is an active member of, whichever profile they are working with.
    """
    
    def get_member_organization_ids(self):
        return self.request.user.user_organizations.filter(
            is_active=True
        ).values_list('organization_id', flat=True)
    
    def get_member_organization(self):
        """Get the one the user is working with, or else the first of them, or None."""
        memberships = self.request.user.user_organizations.filter(is_active=True)
        membership = (
            memberships.filter(organization=get_active_profile_organization(self.request.user)).first()
            or memberships.first()
        )
        return membership.organization if membership else None
