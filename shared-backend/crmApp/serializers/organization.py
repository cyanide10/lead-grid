"""
Organization related serializers
"""

import logging
import os

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from crmApp.models import Organization, UserOrganization, UserProfile, Vendor
from crmApp.services import LinearService, RBACService, sales_pipeline
from .auth import UserSerializer

logger = logging.getLogger(__name__)


class OrganizationSerializer(serializers.ModelSerializer):
    """Full organization serializer"""
    member_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Organization
        fields = [
            'id', 'name', 'slug', 'description', 'industry',
            'website', 'phone', 'email', 'address', 'city',
            'state', 'zip_code', 'country', 'settings',
            'linear_team_id', 'subscription_plan', 'subscription_status',
            'is_active', 'created_at', 'updated_at', 'member_count'
        ]
        read_only_fields = ['id', 'slug', 'created_at', 'updated_at']
    
    def get_member_count(self, obj):
        return obj.user_organizations.filter(is_active=True).count()


class OrganizationCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating organizations"""
    
    class Meta:
        model = Organization
        fields = [
            'name', 'description', 'industry', 'website',
            'phone', 'email', 'address', 'city', 'state',
            'zip_code', 'country'
        ]
    
    def validate_name(self, value):
        """Validate that organization name is unique"""
        if Organization.objects.filter(name__iexact=value).exists():
            raise serializers.ValidationError(
                "An organization with this name already exists. Please choose a different name."
            )
        return value
    
    def create(self, validated_data):
        # The slug will be auto-generated in the model's save method
        organization = Organization.objects.create(**validated_data)
        
        # Automatically assign Linear team ID when organization is created
        # This ensures every organization has Linear integration ready
        self._assign_linear_team_id(organization)
        
        # Add the creator as owner
        user = self.context['request'].user
        UserOrganization.objects.create(
            user=user,
            organization=organization,
            is_owner=True,
            is_active=True
        )
        
        # Create vendor profile for the user
        self._create_vendor_profile(user, organization)
        
        # Create default permissions for the organization
        RBACService.create_default_permissions(organization)
        
        # Create default pipeline for the organization
        sales_pipeline.create_default_pipeline(organization)
        
        return organization
    
    def _assign_linear_team_id(self, organization):
        """
        Give the organization a Linear team for its issues:
        LINEAR_TEAM_ID from the settings, or else the first team of the Linear account.
        """
        team_id = getattr(settings, 'LINEAR_TEAM_ID', None)
        if not team_id:
            api_key = getattr(settings, 'LINEAR_API_KEY', None) or os.getenv('LINEAR_API_KEY', '')
            if api_key:
                try:
                    teams = LinearService(api_key=api_key).get_teams()
                    team_id = teams[0]['id'] if teams else None
                except Exception as e:
                    logger.warning(f"Failed to fetch Linear teams for organization {organization.name}: {e}")
        
        if not team_id:
            logger.warning(
                f"Organization {organization.name} (ID: {organization.id}) has no Linear team. "
                "Set LINEAR_TEAM_ID or LINEAR_API_KEY to sync its issues to Linear."
            )
            return
        
        organization.linear_team_id = team_id
        organization.save(update_fields=['linear_team_id'])
    
    def _create_vendor_profile(self, user, organization):
        """Create vendor profile and vendor record for the user"""
        vendor_profile = UserProfile.objects.filter(user=user, profile_type='vendor').first()
        if not vendor_profile:
            vendor_profile = UserProfile(user=user, profile_type='vendor', is_primary=True)
        vendor_profile.organization = organization
        vendor_profile.status = 'active'
        vendor_profile.activated_at = timezone.now()
        vendor_profile.save()
        
        Vendor.objects.update_or_create(
            user=user,
            organization=organization,
            defaults={
                'user_profile': vendor_profile,
                'name': organization.name,
                'email': user.email,
                'status': 'active'
            }
        )


class OrganizationUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating organizations"""
    
    class Meta:
        model = Organization
        fields = [
            'name', 'description', 'industry', 'website',
            'phone', 'email', 'address', 'city', 'state',
            'zip_code', 'country', 'settings', 'linear_team_id', 'is_active'
        ]
    
    def validate_name(self, value):
        """Validate that organization name is unique when updating"""
        if Organization.objects.filter(name__iexact=value).exclude(id=self.instance.id).exists():
            raise serializers.ValidationError(
                "An organization with this name already exists. Please choose a different name."
            )
        
        return value


class UserOrganizationSerializer(serializers.ModelSerializer):
    """Serializer for user-organization relationships"""
    user = UserSerializer(read_only=True)
    organization = OrganizationSerializer(read_only=True)
    user_id = serializers.IntegerField(write_only=True, required=False)
    organization_id = serializers.IntegerField(write_only=True, required=False)
    
    class Meta:
        model = UserOrganization
        fields = [
            'id', 'user', 'organization', 'user_id', 'organization_id',
            'is_active', 'is_owner', 'joined_at'
        ]
        read_only_fields = ['id', 'joined_at']
