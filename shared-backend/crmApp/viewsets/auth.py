"""
Authentication and User ViewSets
"""

import logging

from django.contrib.auth import logout
from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, AllowAny, IsAuthenticated
from rest_framework.response import Response

from crmApp.models import User, UserProfile
from crmApp.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    UserCreateSerializer,
    UserProfileCreateSerializer,
    UserProfileSerializer,
    UserProfileUpdateSerializer,
    UserSerializer,
    UserUpdateSerializer,
)
from crmApp.services.jwt_service import JWTService
from crmApp.utils.profile_context import owns_organization
from crmApp.viewsets.mixins import ActionSerializerMixin, QueryFilterMixin

logger = logging.getLogger(__name__)


def change_own_password(request):
    """Change the current user's password, and answer the request."""
    serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
    serializer.is_valid(raise_exception=True)
    
    user = request.user
    user.set_password(serializer.validated_data['new_password'])
    user.password_changed_at = timezone.now()
    user.save()
    return Response({'message': 'Password changed successfully.'})


class UserViewSet(ActionSerializerMixin, QueryFilterMixin, viewsets.ModelViewSet):
    """
    ViewSet for User management.
    Creating a user is the registration, so it works without signing in.
    Apart from administrators, everyone only gets at their own account.
    """
    queryset = User.objects.all()
    serializer_class = UserSerializer
    serializer_classes = {'create': UserCreateSerializer, 'update': UserUpdateSerializer}
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        return [AllowAny()] if self.action == 'create' else super().get_permissions()
    
    def get_queryset(self):
        users = super().get_queryset()
        return users if self.request.user.is_administrator else users.filter(id=self.request.user.id)
    
    def create(self, request, *args, **kwargs):
        """Register a new user and return token"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response({
            'user': UserSerializer(user).data,
            'token': token.key,
            'message': 'Registration successful'
        }, status=status.HTTP_201_CREATED)
    
    @action(detail=False, methods=['get'])
    def me(self, request):
        """Get current user profile with all profiles"""
        return Response(self.get_serializer(request.user).data)
    
    @action(detail=False, methods=['put', 'patch'])
    def update_profile(self, request):
        """Update current user profile"""
        serializer = UserUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)
    
    @action(detail=False, methods=['post'])
    def change_password(self, request):
        """Change current user's password (the same as POST /api/auth/change-password/)"""
        return change_own_password(request)
    
    @action(detail=True, methods=['get'])
    def profiles(self, request, pk=None):
        """Get all profiles for a specific user"""
        profiles = self.apply_filters(self.get_object().user_profiles.all(), {'organization_id': 'organization_id'})
        return Response(UserProfileSerializer(profiles, many=True).data)


class UserProfileViewSet(ActionSerializerMixin, QueryFilterMixin, viewsets.ModelViewSet):
    """
    ViewSet for UserProfile management (multi-tenancy).
    Manages user profiles across organizations (vendor, employee, customer).
    
    Users see their own profiles, and owners also those in their organization.
    Only owners can change them. To switch between profiles, there is role_selection.py.
    """
    queryset = UserProfile.objects.all()
    serializer_class = UserProfileSerializer
    serializer_classes = {'create': UserProfileCreateSerializer, 'update': UserProfileUpdateSerializer}
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        profiles = UserProfile.objects.select_related('user', 'organization')
        user = self.request.user
        if not user.is_administrator:
            ownerships = user.user_organizations.filter(is_owner=True, is_active=True)
            profiles = profiles.filter(Q(user=user) | Q(organization_id__in=ownerships.values('organization_id')))
        return self.apply_filters(profiles, {
            'user_id': 'user_id',
            'organization_id': 'organization_id',
            'profile_type': 'profile_type',
            'status': 'status',
        })
    
    def _check_owner(self, organization_id):
        user = self.request.user
        if not user.is_administrator and not owns_organization(user, organization_id):
            raise PermissionDenied('Only organization owners can manage profiles.')
    
    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)
        if request.method not in SAFE_METHODS:
            self._check_owner(obj.organization_id)
    
    def perform_create(self, serializer):
        """Users can only add profiles for themselves. A vendor profile gives all rights in its organization."""
        profile = serializer.validated_data
        if not self.request.user.is_administrator and profile['user'] != self.request.user:
            raise PermissionDenied('You can only create profiles for yourself.')
        if profile.get('organization'):
            self._check_owner(profile['organization'].id)
        serializer.save()
    
    def _respond(self, message, profile):
        return Response({'message': message, 'profile': UserProfileSerializer(profile).data})
    
    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        """Activate a user profile"""
        profile = self.get_object()
        profile.activate()
        return self._respond('Profile activated successfully.', profile)
    
    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        """Deactivate a user profile"""
        profile = self.get_object()
        profile.deactivate()
        return self._respond('Profile deactivated successfully.', profile)
    
    @action(detail=True, methods=['post'])
    def suspend(self, request, pk=None):
        """Suspend a user profile"""
        profile = self.get_object()
        profile.suspend()
        return self._respond('Profile suspended successfully.', profile)
    
    @action(detail=False, methods=['get'])
    def my_profiles(self, request):
        """Get all profiles for the current authenticated user"""
        profiles = self.apply_filters(request.user.user_profiles.all(), {'organization_id': 'organization_id'})
        return Response(UserProfileSerializer(profiles, many=True).data)


class LoginViewSet(viewsets.ViewSet):
    """
    ViewSet for user authentication.
    Returns JWT tokens with embedded RBAC claims.
    """
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer
    
    def create(self, request):
        """
        Login endpoint - returns JWT tokens with RBAC claims
        
        Response includes:
        - access: JWT access token (valid 1 day) with RBAC claims
        - refresh: JWT refresh token (valid 7 days)
        - user: User information
        - token_type: 'Bearer'
        - token, legacy_token: The same permanent token, under the names that
          the Android app and the web app use
        """
        serializer = LoginSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        
        user.last_login_at = timezone.now()
        user.save(update_fields=['last_login_at'])
        
        tokens = JWTService.generate_tokens_for_user(user)
        legacy_token, _ = Token.objects.get_or_create(user=user)
        logger.info(f"Login successful for user: {user.email}")
        
        return Response({
            'user': UserSerializer(user).data,
            'access': tokens['access'],
            'refresh': tokens['refresh'],
            'token_type': 'Bearer',
            'access_expires_in': tokens['access_expires_in'],
            'refresh_expires_in': tokens['refresh_expires_in'],
            'token': legacy_token.key,
            'legacy_token': legacy_token.key,
            'message': 'Login successful'
        })


class LogoutViewSet(viewsets.ViewSet):
    """
    ViewSet for user logout.
    """
    permission_classes = [IsAuthenticated]
    
    def create(self, request):
        """
        Logout endpoint - deletes the permanent token, on all of the user's devices.
        JWTs can't be deleted. They stay valid until they expire.
        """
        Token.objects.filter(user=request.user).delete()
        logout(request)
        return Response({'message': 'Successfully logged out.'})


class ChangePasswordViewSet(viewsets.ViewSet):
    """
    ViewSet for changing user password.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer
    
    def create(self, request):
        """Change password endpoint"""
        return change_own_password(request)
