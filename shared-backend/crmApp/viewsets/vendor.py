"""
Vendor ViewSet
"""

from django.db.models import Count
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from crmApp.models import Issue, Vendor
from crmApp.serializers import (
    VendorSerializer,
    VendorCreateSerializer,
    VendorListSerializer,
)
from crmApp.viewsets.mixins import (
    ActionSerializerMixin,
    IssueListMixin,
    OrganizationFilterMixin,
    QueryFilterMixin,
    ResourcePermissionMixin,
)


class VendorViewSet(
    ActionSerializerMixin,
    ResourcePermissionMixin,
    OrganizationFilterMixin,
    QueryFilterMixin,
    IssueListMixin,
    viewsets.ModelViewSet,
):
    """
    ViewSet for Vendor management.
    Everyone in an organization can view its vendors; changing them needs permission.
    """
    resource = 'vendor'
    visible_to_customers = True
    queryset = Vendor.objects.select_related('organization')
    serializer_class = VendorSerializer
    serializer_classes = {'list': VendorListSerializer, 'create': VendorCreateSerializer}
    
    def get_queryset(self):
        """
        Vendors of the user's organization (for customers: of all where they are a customer).
        Query parameters: organization, status, vendor_type, search.
        """
        queryset = self.filter_by_organization(super().get_queryset(), self.request)
        queryset = self.apply_status_filter(queryset, self.request)
        queryset = self.apply_status_filter(queryset, self.request, 'vendor_type')
        return self.apply_search_filter(queryset, self.request, ['name', 'email', 'contact_person'])
    
    def perform_create(self, serializer):
        organization = self.get_own_organization()
        self.check_requested_organization(organization)
        serializer.save(organization=organization)
    
    @action(detail=False, methods=['get'])
    def types(self, request):
        """Get list of vendor types"""
        types = self.get_queryset().order_by().values_list('vendor_type', flat=True).distinct()
        return Response(list(types))
    
    @action(detail=True, methods=['get'])
    def issues(self, request, pk=None):
        """Issues related to this vendor. Query parameters: status, priority."""
        issues = Issue.objects.filter(vendor=self.get_object())
        return self.get_issue_list(issues, filters=('status', 'priority'))
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get vendor statistics"""
        queryset = self.get_queryset().order_by()
        by_status = dict(queryset.values_list('status').annotate(Count('id')))
        by_type = dict(queryset.exclude(vendor_type='').values_list('vendor_type').annotate(Count('id')))
        return Response({
            'total': sum(by_status.values()),
            'active': by_status.get('active', 0),
            'inactive': by_status.get('inactive', 0),
            'by_type': by_type
        })
