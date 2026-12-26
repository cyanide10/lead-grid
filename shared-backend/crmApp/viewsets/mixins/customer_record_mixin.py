"""
Mixin for what an organization records about its customers: orders and payments.
"""

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS

from .permission_mixins import PermissionCheckMixin


class CustomerRecordMixin(PermissionCheckMixin):
    """
    Vendors and employees can use the records of their organization, as far as their permissions
    for the resource allow. Customers can view their own records, in all organizations.
    
    Goes before ModelViewSet in the list of base classes.
    """
    resource = None  # For example 'order'
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    
    def check_permissions(self, request):
        super().check_permissions(request)
        if self.action in (None, 'metadata'):  # Method not allowed, or OPTIONS
            return
        if self.is_customer():
            if request.method not in SAFE_METHODS:
                raise PermissionDenied(f'Customers can only view their {self.resource}s.')
            return
        
        permission = 'read' if request.method in SAFE_METHODS else {
            'create': 'create',
            'destroy': 'delete'
        }.get(self.action, 'update')
        self.check_permission(request, self.resource, permission)
    
    def get_queryset(self):
        queryset = super().get_queryset()
        if self.is_customer():
            return queryset.filter(customer__user=self.request.user)
        return queryset.filter(organization=self.get_organization_from_request(self.request))
    
    def get_serializer_context(self):
        # For SameOrganizationMixin
        return {
            **super().get_serializer_context(),
            'organization': self.get_organization_from_request(self.request)
        }
    
    def perform_create(self, serializer):
        serializer.save(
            organization=self.get_organization_from_request(self.request),
            created_by=self.request.user
        )
