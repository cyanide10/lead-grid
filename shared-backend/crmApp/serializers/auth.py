"""
Authentication and User related serializers
"""

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from crmApp.models import (
    EmailVerificationToken,
    Employee,
    PasswordResetToken,
    RefreshToken,
    User,
    UserOrganization,
    UserProfile,
    UserRole,
)


class UserSerializer(serializers.ModelSerializer):
    """Full user serializer with all fields and profiles"""
    full_name = serializers.CharField(read_only=True)
    profiles = serializers.SerializerMethodField()
    organizations = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'email', 'username', 'first_name', 'last_name',
            'full_name', 'profile_image', 'phone', 'is_active',
            'is_verified', 'is_staff', 'two_factor_enabled',
            'last_login_at', 'email_verified_at', 'profiles',
            'organizations', 'created_at', 'updated_at',
            'title', 'department', 'bio', 'location', 'timezone', 'language'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'last_login_at']
    
    def get_profiles(self, user):
        """
        Get the active profiles. Every user has one as an employee from the start, but it
        only counts while they have a job: an active employee record and membership.
        """
        profiles = user.user_profiles.filter(status='active').select_related('user', 'organization')
        return UserProfileSerializer([
            profile for profile in profiles
            if profile.profile_type != 'employee' or self._has_job(user, profile.organization)
        ], many=True).data
    
    @staticmethod
    def _has_job(user, organization):
        return (
            organization is not None
            and Employee.objects.filter(user=user, organization=organization, status='active').exists()
            and UserOrganization.objects.filter(user=user, organization=organization, is_active=True).exists()
        )
    
    def get_organizations(self, user):
        """Get all organizations user belongs to with ownership status"""
        memberships = UserOrganization.objects.filter(user=user, is_active=True).select_related('organization')
        return [{
            'id': membership.organization.id,
            'name': membership.organization.name,
            'slug': membership.organization.slug,
            'is_owner': membership.is_owner,
            'joined_at': membership.joined_at,
        } for membership in memberships]


class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for user profiles (multi-tenancy)"""
    profile_type_display = serializers.CharField(source='get_profile_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    organization_name = serializers.SerializerMethodField()
    organization = serializers.SerializerMethodField()  # Return as nested object instead of ID
    user_email = serializers.CharField(source='user.email', read_only=True)
    roles = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    
    class Meta:
        model = UserProfile
        fields = [
            'id', 'user', 'user_email', 'organization', 'organization_name',
            'profile_type', 'profile_type_display', 'is_primary',
            'status', 'status_display', 'activated_at', 'deactivated_at',
            'roles', 'is_owner', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_organization(self, profile):
        """Return organization as nested object for mobile app compatibility"""
        fields = (
            'id', 'name', 'slug', 'description', 'website', 'phone', 'email',
            'address', 'city', 'state', 'country', 'postal_code', 'is_active',
        )
        organization = profile.organization
        return {field: getattr(organization, field) for field in fields} if organization else None
    
    def get_organization_name(self, profile):
        if profile.profile_type == 'customer':
            return "Independent Customer"  # They don't belong to an organization
        
        organization = self._find_organization(profile) or profile.organization
        return organization.name if organization else None
    
    def get_roles(self, profile):
        """Get user's roles for this organization"""
        organization = profile.organization or self._find_organization(profile)
        if not organization:
            return []
        
        roles = []
        if profile.profile_type == 'employee':
            employee = Employee.objects.filter(
                user=profile.user, organization=organization, status='active', role__isnull=False
            ).select_related('role').first()
            if employee:
                roles.append((employee.role, True))
        
        user_roles = UserRole.objects.filter(user=profile.user, organization=organization, is_active=True)
        roles += [(user_role.role, False) for user_role in user_roles.select_related('role')]
        return [
            {'id': role.id, 'name': role.name, 'slug': role.slug, 'is_primary': is_primary}
            for role, is_primary in roles
        ]
    
    def get_is_owner(self, profile):
        """Check if user is owner of this organization"""
        organization = profile.organization or self._find_organization(profile)
        return organization is not None and UserOrganization.objects.filter(
            user=profile.user, organization=organization, is_owner=True, is_active=True
        ).exists()
    
    @staticmethod
    def _find_organization(profile):
        """Get the organization that a vendor owns or an employee works for, by the records of that."""
        if profile.profile_type == 'vendor':
            records = UserOrganization.objects.filter(user=profile.user, is_owner=True, is_active=True)
        elif profile.profile_type == 'employee':
            records = Employee.objects.filter(user=profile.user, status='active')
        else:
            return None
        record = records.select_related('organization').first()
        return record.organization if record else None


class UserProfileCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating user profiles"""
    
    class Meta:
        model = UserProfile
        fields = [
            'user', 'organization', 'profile_type', 'is_primary', 'status'
        ]
    
    def validate(self, attrs):
        """Validate that profile doesn't already exist for this user"""
        user = attrs.get('user')
        profile_type = attrs.get('profile_type')
        
        # Check if user already has this profile type
        if UserProfile.objects.filter(
            user=user,
            profile_type=profile_type
        ).exists():
            raise serializers.ValidationError(
                f"User already has a {profile_type} profile. Each user can only have one profile of each type."
            )
        
        # Validate organization requirement - only vendor profiles require organization
        organization = attrs.get('organization')
        if profile_type == 'vendor' and not organization:
            raise serializers.ValidationError(
                "Vendor profile must have an organization."
            )
        
        # Employee and customer profiles should not have organization specified
        if profile_type in ['employee', 'customer'] and organization:
            raise serializers.ValidationError(
                f"{profile_type} profiles should not have an organization directly assigned."
            )
        
        return attrs


class UserProfileUpdateSerializer(UserProfileSerializer):
    """Serializer for updating user profiles. Whose profile it is and its type can't change."""
    
    class Meta(UserProfileSerializer.Meta):
        read_only_fields = [field for field in UserProfileSerializer.Meta.fields if field != 'status']


class UserCreateSerializer(serializers.ModelSerializer):
    """Serializer for user registration"""
    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password]
    )
    password_confirm = serializers.CharField(write_only=True, required=True)
    
    class Meta:
        model = User
        fields = [
            'email', 'username', 'first_name', 'last_name',
            'password', 'password_confirm', 'phone', 'profile_image'
        ]
    
    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({
                "password": "Password fields didn't match."
            })
        return attrs
    
    def create(self, validated_data):
        """
        Create a new user with ALL three profile types (vendor, employee, customer).
        Users can switch between profiles after registration.
        - vendor profile: Set as primary by default (organization will be created later from settings)
        - employee profile: Available when user joins organization via invitation
        - customer profile: Available for browsing vendors and placing orders
        """
        validated_data.pop('password_confirm')
        with transaction.atomic():
            user = User.objects.create_user(**validated_data)
            for profile_type in ('vendor', 'employee', 'customer'):
                UserProfile.objects.create(
                    user=user,
                    profile_type=profile_type,
                    is_primary=profile_type == 'vendor',
                    status='active',
                    activated_at=timezone.now()
                )
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating user profile"""
    
    class Meta:
        model = User
        fields = [
            'username', 
            'first_name', 
            'last_name', 
            'phone', 
            'profile_image',
            'title',
            'department',
            'bio',
            'location',
            'timezone',
            'language',
        ]


class LoginSerializer(serializers.Serializer):
    """Serializer for user login. The username may also be the email address"""
    username = serializers.CharField(required=True)
    password = serializers.CharField(
        required=True,
        write_only=True,
        style={'input_type': 'password'}
    )
    
    def validate(self, attrs):
        email = attrs['username']
        if '@' not in email:
            email = User.objects.filter(username=email).values_list('email', flat=True).first()
        
        # None too if the account is disabled
        user = email and authenticate(
            request=self.context.get('request'),
            email=email,
            password=attrs['password']
        )
        if not user:
            raise serializers.ValidationError({
                'non_field_errors': ['Unable to log in with provided credentials.']
            })
        
        attrs['user'] = user
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer for changing password"""
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(
        required=True,
        write_only=True,
        validators=[validate_password]
    )
    new_password_confirm = serializers.CharField(required=True, write_only=True)
    
    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({
                "new_password": "Password fields didn't match."
            })
        return attrs
    
    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Old password is incorrect.")
        return value


class RefreshTokenSerializer(serializers.ModelSerializer):
    """Serializer for refresh tokens"""
    
    class Meta:
        model = RefreshToken
        fields = ['id', 'user', 'token', 'expires_at', 'is_revoked', 'created_at']
        read_only_fields = ['id', 'created_at']


class PasswordResetTokenSerializer(serializers.ModelSerializer):
    """Serializer for password reset tokens"""
    
    class Meta:
        model = PasswordResetToken
        fields = ['id', 'user', 'token', 'expires_at', 'is_used', 'created_at']
        read_only_fields = ['id', 'created_at']


class EmailVerificationTokenSerializer(serializers.ModelSerializer):
    """Serializer for email verification tokens"""
    
    class Meta:
        model = EmailVerificationToken
        fields = ['id', 'user', 'token', 'expires_at', 'is_used', 'created_at']
        read_only_fields = ['id', 'created_at']
