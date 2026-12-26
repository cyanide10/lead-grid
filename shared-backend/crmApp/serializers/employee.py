"""
Employee related serializers
"""

from rest_framework import serializers
from crmApp.models import Employee, Role, User
from .auth import UserSerializer, UserProfileSerializer
from .mixins import FullAnswerMixin, RelatedIdField


class EmployeeListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for employee lists"""
    full_name = serializers.SerializerMethodField()
    manager_name = serializers.SerializerMethodField()
    role_name = serializers.CharField(source='role.name', read_only=True)
    
    class Meta:
        model = Employee
        fields = [
            'id', 'code', 'full_name', 'email', 'phone',
            'department', 'job_title', 'role', 'role_name', 'status', 'manager_name'
        ]
    
    def get_full_name(self, obj):
        return obj.full_name
    
    def get_manager_name(self, obj):
        if obj.manager:
            return obj.manager.full_name
        return None


class EmployeeSerializer(serializers.ModelSerializer):
    """Full employee serializer"""
    user = UserSerializer(read_only=True, allow_null=True)
    user_profile = UserProfileSerializer(read_only=True, allow_null=True)
    manager = EmployeeListSerializer(read_only=True, allow_null=True)
    role = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(),  # When updating, only those of the organization (see get_fields)
        required=False,
        allow_null=True
    )
    role_name = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    employment_type_display = serializers.CharField(source='get_employment_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    zip_code = serializers.CharField(source='postal_code', required=False, allow_null=True)  # Alias for frontend compatibility
    
    def get_fields(self):
        fields = super().get_fields()
        if isinstance(self.instance, Employee):
            fields['role'].queryset = Role.objects.filter(organization=self.instance.organization)
        return fields
    
    class Meta:
        model = Employee
        fields = [
            'id', 'organization', 'user', 'user_profile', 'code',
            'first_name', 'last_name', 'full_name', 'email', 'phone',
            'profile_image', 'department', 'job_title', 'role', 'role_name',
            'employment_type', 'employment_type_display',
            'hire_date', 'termination_date', 'status', 'status_display',
            'emergency_contact', 'salary', 'commission_rate', 'manager',
            'address', 'city', 'state', 'postal_code', 'zip_code', 'country',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'organization', 'code', 'user_profile', 'created_at', 'updated_at']
    
    def get_full_name(self, obj):
        return obj.full_name
    
    def get_role_name(self, obj):
        """Safely get role name, handling None role"""
        return obj.role.name if obj.role else None
    

class EmployeeCreateSerializer(FullAnswerMixin, serializers.ModelSerializer):
    """Serializer for creating employees"""
    answer_serializer = EmployeeSerializer
    
    user_id = RelatedIdField(User, required=False, allow_null=True)
    manager_id = RelatedIdField(Employee, required=False, allow_null=True)
    role_id = RelatedIdField(Role, required=False, allow_null=True)
    zip_code = serializers.CharField(source='postal_code', required=False, allow_null=True)
    
    class Meta:
        model = Employee
        fields = [
            'organization', 'user_id', 'first_name', 'last_name',
            'email', 'phone', 'profile_image', 'department', 'job_title',
            'role_id', 'employment_type', 'hire_date', 'status',
            'emergency_contact', 'salary', 'commission_rate', 'manager_id',
            'address', 'city', 'state', 'zip_code', 'country'
        ]
    
    def validate_email(self, value):
        """Validate email is unique within organization"""
        if not value:
            return value
        
        organization = self.initial_data.get('organization')
        if organization:
            # Check if employee with this email exists in the organization
            if Employee.objects.filter(
                organization_id=organization,
                email__iexact=value
            ).exists():
                raise serializers.ValidationError(
                    "An employee with this email already exists in your organization."
                )
        
        return value.lower()
    
    def validate_phone(self, value):
        """Validate phone number format"""
        if not value:
            return value
        
        # Remove common separators
        cleaned = value.replace('-', '').replace(' ', '').replace('(', '').replace(')', '')
        
        # Check if it's mostly digits
        if not cleaned.replace('+', '').isdigit():
            raise serializers.ValidationError(
                "Phone number should only contain digits, spaces, hyphens, and parentheses."
            )
        
        # Check minimum length
        if len(cleaned) < 10:
            raise serializers.ValidationError(
                "Phone number must be at least 10 digits."
            )
        
        return value
    
    def validate_salary(self, value):
        """Validate salary is positive"""
        if value is not None and value < 0:
            raise serializers.ValidationError(
                "Salary cannot be negative."
            )
        return value
    
    def validate_commission_rate(self, value):
        """Validate commission rate is between 0 and 100"""
        if value is not None:
            if value < 0 or value > 100:
                raise serializers.ValidationError(
                    "Commission rate must be between 0 and 100 percent."
                )
        return value
    
    def validate(self, attrs):
        """Object-level validation"""
        # Ensure first_name and last_name are provided
        if not attrs.get('first_name') or not attrs.get('last_name'):
            raise serializers.ValidationError(
                "Both first name and last name are required."
            )
        
        # If employment_type is contract, check hire_date is provided
        if attrs.get('employment_type') == 'contract' and not attrs.get('hire_date'):
            raise serializers.ValidationError({
                'hire_date': "Hire date is required for contract employees."
            })
        
        # Validate that user is not already an employee of another organization
        user_id = self.initial_data.get('user_id')
        organization = attrs.get('organization')
        
        if user_id and organization:
            # Check if user is already an employee of a different organization
            existing_employee = Employee.objects.filter(
                user_id=user_id,
                status='active'
            ).exclude(organization=organization).first()
            
            if existing_employee:
                raise serializers.ValidationError({
                    'user_id': f"This user is already an employee of {existing_employee.organization.name}. An employee cannot belong to multiple organizations."
                })
        
        return attrs
    
    def create(self, validated_data):
        """
        Create employee. UserProfile is NOT auto-created.
        UserProfile should only be created when a vendor explicitly assigns
        an employee through the proper workflow (e.g., via invite/assignment endpoint).
        """
        user_id = validated_data.pop('user_id', None)
        manager_id = validated_data.pop('manager_id', None)
        role_id = validated_data.pop('role_id', None)
        
        employee = Employee(**validated_data)
        
        if user_id:
            from crmApp.models import User
            employee.user = User.objects.get(id=user_id)
            
            # Validate user is not already an active employee elsewhere
            existing_active = Employee.objects.filter(
                user_id=user_id,
                status='active'
            ).first()
            
            if existing_active:
                raise serializers.ValidationError({
                    'user_id': f"This user is already an active employee of {existing_active.organization.name}. "
                               "An employee cannot belong to multiple organizations."
                })
        
        if manager_id:
            employee.manager = Employee.objects.get(id=manager_id)
        
        if role_id:
            from crmApp.models import Role
            employee.role = Role.objects.get(id=role_id)
        
        employee.save()
        
        # Note: UserProfile is NOT auto-created here. It should be created explicitly
        # when the vendor assigns the employee through the proper assignment workflow.
        # This ensures employees don't have profiles until explicitly assigned.
        
        return employee
