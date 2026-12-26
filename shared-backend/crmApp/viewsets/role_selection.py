"""
Role Selection ViewSet
Handles switching between user profiles (vendor, employee, client)
"""

from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.models import UserProfile
from crmApp.serializers import UserProfileSerializer, UserSerializer
from crmApp.utils.profile_context import get_user_active_profile
from crmApp.utils.queries import find_by_id


class RoleSelectionViewSet(viewsets.ViewSet):
    """
    ViewSet for role selection after login.
    Allows users to select which profile to use (vendor, employee, customer).
    """
    permission_classes = [IsAuthenticated]
    
    def _get_profiles(self):
        return UserProfile.objects.filter(
            user=self.request.user,
            status='active'
        ).select_related('user', 'organization')
    
    @action(detail=False, methods=['get'])
    def available_roles(self, request):
        """
        Get all available roles/profiles for the current user.
        Returns active profiles across all organizations.
        """
        profiles = UserProfileSerializer(self._get_profiles(), many=True).data
        return Response({'profiles': profiles, 'count': len(profiles)})
    
    @action(detail=False, methods=['post'])
    def select_role(self, request):
        """
        Select a specific role/profile to use.
        Updates the user's active profile and returns updated user data.
        
        Expected payload:
        {
            "profile_id": 123  # UserProfile ID to activate
        }
        """
        profile_id = request.data.get('profile_id')
        if not profile_id:
            return Response({'error': 'profile_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        profile = find_by_id(self._get_profiles(), profile_id)
        if not profile:
            return Response({'error': 'Profile not found or not active'}, status=status.HTTP_404_NOT_FOUND)
        
        with transaction.atomic():
            UserProfile.objects.filter(user=request.user).update(is_primary=False)
            profile.is_primary = True
            profile.save(update_fields=['is_primary'])
        
        return Response({
            'message': f'Switched to {profile.get_profile_type_display()} role',
            'user': UserSerializer(request.user).data,
            'active_profile': UserProfileSerializer(profile).data
        })
    
    @action(detail=False, methods=['get'])
    def current_role(self, request):
        """
        Get the current active role/profile.
        Returns the primary profile if set, or the first active profile.
        """
        profile = get_user_active_profile(request.user)
        if not profile:
            return Response({'error': 'No active profile found'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'profile': UserProfileSerializer(profile).data})
