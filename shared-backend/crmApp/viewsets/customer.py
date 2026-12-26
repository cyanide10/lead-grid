"""
Customer ViewSet
"""

import logging

from django.http import Http404
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from crmApp.models import Customer, CustomerOrganization, Employee, Organization
from crmApp.serializers import (
    CustomerSerializer,
    CustomerCreateSerializer,
    CustomerListSerializer,
    CustomerOrganizationSerializer,
)
from crmApp.utils.queries import count_by, customers_in, find_by_id
from crmApp.viewsets.mixins import (
    ActionSerializerMixin,
    CustomerActionsMixin,
    ResourcePermissionMixin,
)

logger = logging.getLogger(__name__)


class CustomerViewSet(
    ActionSerializerMixin,
    ResourcePermissionMixin,
    CustomerActionsMixin,
    viewsets.ModelViewSet,
):
    """
    ViewSet for Customer management.
    Customers only see themselves.
    """
    resource = 'customer'
    unchecked_actions = ('add_note',)
    queryset = Customer.objects.select_related('organization', 'assigned_to').prefetch_related(
        'customer_organizations',
        'customer_organizations__organization',
        'customer_organizations__assigned_employee'
    )
    serializer_class = CustomerSerializer
    serializer_classes = {'list': CustomerListSerializer, 'create': CustomerCreateSerializer}
    search_fields = ['name', 'first_name', 'last_name', 'company_name', 'email', 'phone']
    
    def get_required_permission(self):
        if self.action == 'retrieve' and not self.is_customer():
            return 'read'
        return super().get_required_permission()
    
    def get_object_organization(self, customer):
        # A customer can have several. Vendors can use all their own customers, whichever profile is active
        own_link = customer.customer_organizations.filter(
            organization__user_profiles__user=self.request.user,
            organization__user_profiles__profile_type='vendor',
            organization__user_profiles__status='active'
        ).first()
        return own_link.organization if own_link else self.get_own_organization()
    
    def _get_organization_ids(self):
        """The organizations that the user owns or works for"""
        return list(self.request.user.user_profiles.filter(
            status='active',
            organization__isnull=False
        ).exclude(profile_type='customer').values_list('organization_id', flat=True))
    
    def get_queryset(self):
        """
        Customers of the user's organizations. The list has only active ones by default.
        Query parameters: organization, and for the list also customer_type, search
        and status ('all' for every status).
        """
        customers = super().get_queryset()
        params = self.request.query_params
        
        if self.is_customer():
            customers = customers.filter(user=self.request.user)
        else:
            customers = customers.filter(customers_in(self._get_organization_ids()))
        
        try:
            customers = customers.filter(customers_in([int(params['organization'])]))
        except (KeyError, ValueError):
            pass  # Not given, or not a number
        
        if self.action == 'list':
            status_filter = params.get('status') or 'active'
            if status_filter.lower() != 'all':
                customers = customers.filter(status=status_filter)
            if params.get('customer_type'):
                customers = customers.filter(customer_type=params['customer_type'])
        return customers
    
    def get_object(self):
        try:
            return super().get_object()
        except Http404:
            raise NotFound(f"Customer with ID {self.kwargs['pk']} not found") from None
    
    def perform_create(self, serializer):
        """
        Create a customer of the user's organization. If someone with this email address
        is a customer already, of any organization, link them to this one instead.
        """
        organization = self.get_own_organization()
        email = serializer.validated_data.get('email')
        customer = Customer.objects.filter(email__iexact=email).first() if email else None
        if not customer:
            serializer.save(organization=organization)
            return
        
        notes = serializer.validated_data.get('notes')
        link, created = CustomerOrganization.objects.get_or_create(
            customer=customer,
            organization=organization,
            defaults={'relationship_status': 'active', 'vendor_notes': notes or ''}
        )
        if notes and not created:
            link.vendor_notes = notes
            link.save()
        logger.info(f"Linked customer {customer.id} to organization {organization.id}, as they have the same email")
        serializer.instance = customer  # For the response
    
    def perform_destroy(self, customer):
        customer.remove_from(self.get_object_organization(customer))
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get customer statistics, of all the user's organizations or that in the query"""
        queryset = self.get_queryset()
        by_status = count_by(queryset, 'status', ['active', 'inactive'])
        return Response({
            'total': queryset.count(),
            **by_status,
            'by_type': count_by(queryset, 'customer_type', ['individual', 'business'])
        })
    
    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        """Deactivate a customer - requires customer:update permission"""
        return self._set_status('inactive', 'Customer deactivated successfully.')
    
    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        """Activate a customer - requires customer:update permission"""
        return self._set_status('active', 'Customer activated successfully.')
    
    def _set_status(self, new_status, message):
        customer = self.get_object()
        customer.status = new_status
        customer.save()
        return Response({'message': message, 'customer': CustomerSerializer(customer).data})
    
    @action(detail=True, methods=['get'])
    def notes(self, request, pk=None):
        """Get customer notes"""
        return Response(self.get_customer_notes(self.get_object()))
    
    @action(detail=True, methods=['post'])
    def add_note(self, request, pk=None):
        """Add a note to customer - requires customer:update or activity:create permission"""
        customer = self.get_object()
        note_text = request.data.get('note')
        if not note_text:
            return Response(
                {'error': 'Note text is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        return Response(self.add_customer_note(customer, note_text), status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['get'])
    def activities(self, request, pk=None):
        """Get customer activities"""
        return Response(self.get_customer_activities(self.get_object()))
    
    @action(detail=True, methods=['post'])
    def add_vendor(self, request, pk=None):
        """
        Link this customer to another vendor organization, given by organization_id.
        Requires customer:update permission there, too.
        """
        customer = self.get_object()
        organization_id = request.data.get('organization_id')
        if not organization_id:
            return Response(
                {'error': 'organization_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        organization = find_by_id(Organization.objects, organization_id)
        if not organization:
            return Response(
                {'error': 'Organization not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        self.check_permission(request, 'customer', 'update', organization)
        
        employee_id = request.data.get('assigned_employee_id')
        if employee_id and not find_by_id(Employee.objects.filter(organization=organization), employee_id):
            return Response(
                {'error': 'Employee not found in this organization'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if CustomerOrganization.objects.filter(customer=customer, organization=organization).exists():
            return Response(
                {'error': 'Customer is already linked to this vendor'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        link = CustomerOrganization.objects.create(
            customer=customer,
            organization=organization,
            relationship_status=request.data.get('relationship_status', 'active'),
            assigned_employee_id=employee_id or None,
            vendor_notes=request.data.get('vendor_notes', ''),
            vendor_customer_code=request.data.get('vendor_customer_code', ''),
            credit_limit=request.data.get('credit_limit'),
            payment_terms=request.data.get('payment_terms', '')
        )
        return Response(CustomerOrganizationSerializer(link).data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['delete'])
    def remove_vendor(self, request, pk=None):
        """
        Unlink this customer from a vendor organization, given by organization_id.
        Requires customer:update permission there, too.
        """
        customer = self.get_object()
        organization_id = request.data.get('organization_id')
        if not organization_id:
            return Response(
                {'error': 'organization_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        link = find_by_id(customer.customer_organizations, organization_id, field='organization_id')
        if not link:
            return Response(
                {'error': 'Customer-vendor relationship not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        self.check_permission(request, 'customer', 'update', link.organization)
        link.delete()
        return Response({'message': 'Customer removed from vendor successfully'})
    
    @action(detail=True, methods=['get'])
    def vendors(self, request, pk=None):
        """Get all vendors (organizations) this customer works with"""
        links = self.get_object().customer_organizations.all()
        return Response(CustomerOrganizationSerializer(links, many=True).data)
