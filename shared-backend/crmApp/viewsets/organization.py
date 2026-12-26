"""
Organization ViewSets
"""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.response import Response

from crmApp.models import Organization, User, UserOrganization
from crmApp.serializers import (
    OrganizationCreateSerializer,
    OrganizationSerializer,
    OrganizationUpdateSerializer,
    UserOrganizationSerializer,
)
from crmApp.utils.profile_context import get_user_active_profile, owns_organization
from crmApp.utils.queries import find_by_id
from crmApp.viewsets.mixins import ActionSerializerMixin


class OrganizationViewSet(ActionSerializerMixin, viewsets.ModelViewSet):
    """
    ViewSet for Organization management.
    Only organization owners can update/delete organizations.
    Employees can only view organizations they belong to.
    """
    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer
    serializer_classes = {'create': OrganizationCreateSerializer, 'update': OrganizationUpdateSerializer}
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """
        Vendors see the organizations that they own, others those that they are a member of
        """
        memberships = UserOrganization.objects.filter(user=self.request.user, is_active=True)
        profile = get_user_active_profile(self.request.user)
        if profile and profile.profile_type == 'vendor':
            memberships = memberships.filter(is_owner=True)
        return Organization.objects.filter(id__in=memberships.values('organization_id'))
    
    def update(self, request, *args, **kwargs):
        if not owns_organization(request.user, self.get_object().id):
            return self._permission_denied(
                'Only organization owners can update organization details. '
                'Employees can only view organizations.'
            )
        return super().update(request, *args, **kwargs)
    
    def destroy(self, request, *args, **kwargs):
        if not owns_organization(request.user, self.get_object().id):
            return self._permission_denied('Only organization owners can delete organizations.')
        return super().destroy(request, *args, **kwargs)
    
    def _permission_denied(self, detail):
        return Response({'error': 'Permission denied', 'detail': detail}, status=status.HTTP_403_FORBIDDEN)
    
    @action(detail=False, methods=['get'])
    def my_organizations(self, request):
        """Get all organizations for current user"""
        return Response(self.get_serializer(self.get_queryset(), many=True).data)
    
    @action(detail=True, methods=['get'])
    def members(self, request, pk=None):
        """Get all members of an organization"""
        memberships = UserOrganization.objects.filter(
            organization=self.get_object(),
            is_active=True
        ).select_related('user', 'organization')
        return Response(UserOrganizationSerializer(memberships, many=True).data)
    
    @action(detail=False, methods=['get'])
    def all_organizations(self, request):
        """
        Get all organizations, for customers: they choose one when they raise an issue.
        Others get the same as from the list.
        """
        profile = get_user_active_profile(request.user)
        if profile and profile.profile_type == 'customer':
            organizations = Organization.objects.order_by('name')
        else:
            organizations = self.get_queryset()
        return Response(self.get_serializer(organizations, many=True).data)
    
    @action(detail=True, methods=['post'])
    def add_member(self, request, pk=None):
        """Add a member to an organization"""
        organization = self.get_object()
        if not owns_organization(request.user, organization.id):
            return Response(
                {'error': 'Only organization owners can add members.'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = UserOrganizationSerializer(data={**request.data, 'organization_id': organization.id})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class UserOrganizationViewSet(viewsets.ModelViewSet):
    """
    ViewSet for the memberships of the user's organizations. Only owners can change them.
    """
    queryset = UserOrganization.objects.all()
    serializer_class = UserOrganizationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        memberships = UserOrganization.objects.filter(user=self.request.user, is_active=True)
        return UserOrganization.objects.filter(
            organization_id__in=memberships.values('organization_id')
        ).select_related('user', 'organization')
    
    def _check_owner(self, organization_id):
        user = self.request.user
        if not user.is_administrator and not owns_organization(user, organization_id):
            raise PermissionDenied('Only organization owners can manage its members.')
    
    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)
        if request.method not in SAFE_METHODS:
            self._check_owner(obj.organization_id)
    
    def perform_create(self, serializer):
        self._check_owner(serializer.validated_data.get('organization_id'))
        serializer.save()
    
    def perform_update(self, serializer):
        # Whose membership it is, and of what, can't change
        membership = serializer.instance
        serializer.save(user_id=membership.user_id, organization_id=membership.organization_id)
    
    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        """Deactivate a user's membership"""
        membership = self.get_object()
        membership.is_active = False
        membership.save()
        return Response({'message': 'Membership deactivated successfully.'})
    
    @action(detail=False, methods=['post'])
    def add_collaborator(self, request):
        """
        Add an existing user as a collaborator to your organization.
        This is for adding partners or external collaborators who already have accounts.
        
        Request body: {"email": "partner@example.com"} or {"user_id": 123}
        """
        ownership = request.user.user_organizations.filter(is_active=True, is_owner=True).first()
        if not ownership:
            return Response(
                {'error': 'You must be an organization owner to add collaborators'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        email = request.data.get('email')
        user_id = request.data.get('user_id')
        if not email and not user_id:
            return Response(
                {'error': 'Either email or user_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user = User.objects.filter(email=email).first() if email else find_by_id(User.objects, user_id)
        if not user:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
        
        membership, created = UserOrganization.objects.get_or_create(
            user=user,
            organization=ownership.organization
        )
        if not created:
            return Response(
                {'error': 'User is already a member of this organization'},
                status=status.HTTP_400_BAD_REQUEST
            )
        return Response({
            'message': 'Collaborator added successfully',
            'membership': UserOrganizationSerializer(membership).data
        }, status=status.HTTP_201_CREATED)
