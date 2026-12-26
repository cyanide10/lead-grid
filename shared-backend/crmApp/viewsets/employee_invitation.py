"""
Employee Invitation ViewSet
Handles adding people who already have an account to an organization, and removing them.
To invite others too, there is POST /api/employees/invite/ (viewsets/employee.py).
"""

from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.models import Employee, Organization, Role, User, UserProfile, UserRole
from crmApp.serializers import UserProfileSerializer
from crmApp.services.employee_invitation import InvitationError, invite_employee
from crmApp.utils.profile_context import owns_organization
from crmApp.utils.queries import find_by_id
from crmApp.viewsets.mixins import MembershipMixin


def _error(message, status_code=status.HTTP_400_BAD_REQUEST):
    return Response({'error': message}, status=status_code)


class EmployeeInvitationViewSet(MembershipMixin, viewsets.ViewSet):
    """
    ViewSet for inviting and managing employees.
    Allows organization owners to invite users as employees.
    """
    permission_classes = [IsAuthenticated]
    
    def _check_owner(self, organization, task):
        """
        Get the error if there is no such organization or the user doesn't own it, or else None.
        
        Args:
            task: What only owners can do, such as 'invite employees'
        """
        if not organization:
            return _error('Organization not found', status.HTTP_404_NOT_FOUND)
        if not owns_organization(self.request.user, organization.id):
            return _error(f'Only organization owners can {task}', status.HTTP_403_FORBIDDEN)
        return None
    
    @action(detail=False, methods=['post'])
    def invite_employee(self, request):
        """
        Invite a user to join as an employee.
        
        Expected payload:
        {
            "email": "employee@example.com",
            "organization_id": 123,
            "role_name": "employee"  # optional: slug of a role, ignored if there is none
        }
        """
        email = request.data.get('email')
        organization_id = request.data.get('organization_id')
        role_name = request.data.get('role_name', 'employee')
        if not email or not organization_id:
            return _error('email and organization_id are required')
        
        organization = find_by_id(Organization.objects, organization_id)
        error = self._check_owner(organization, 'invite employees')
        if error:
            return error
        
        user = User.objects.filter(email=email).first()
        if not user:
            return _error(
                f'User with email {email} does not exist. They need to sign up first.',
                status.HTTP_404_NOT_FOUND
            )
        if UserProfile.objects.filter(user=user, organization=organization, profile_type='employee').exists():
            return _error('User is already an employee of this organization')
        
        try:
            with transaction.atomic():
                employee = invite_employee(
                    organization,
                    email=user.email,
                    first_name=user.first_name or '',
                    last_name=user.last_name or ''
                ).employee
                role = Role.objects.filter(organization=organization, slug=role_name).first()
                if role:
                    UserRole.objects.get_or_create(
                        user=user,
                        role=role,
                        organization=organization,
                        defaults={'is_active': True, 'assigned_by': request.user}
                    )
        except (InvitationError, ValueError) as e:
            return _error(str(e))
        
        return Response({
            'message': f'Successfully added {email} as an employee',
            'profile': UserProfileSerializer(employee.user_profile).data,
            'employee': {
                'id': employee.id,
                'email': employee.email,
                'name': employee.full_name,
                'status': employee.status
            }
        }, status=status.HTTP_201_CREATED)
    
    @action(detail=False, methods=['post'])
    def remove_employee(self, request):
        """
        Remove an employee from the organization.
        Deactivates their employee profile.
        
        Expected payload:
        {
            "user_id": 123,
            "organization_id": 456
        }
        """
        user_id = request.data.get('user_id')
        organization_id = request.data.get('organization_id')
        if not user_id or not organization_id:
            return _error('user_id and organization_id are required')
        
        organization = find_by_id(Organization.objects, organization_id)
        error = self._check_owner(organization, 'remove employees')
        if error:
            return error
        
        profiles = UserProfile.objects.filter(organization=organization, profile_type='employee')
        profile = find_by_id(profiles, user_id, field='user_id')
        if not profile:
            return _error('Employee profile not found', status.HTTP_404_NOT_FOUND)
        
        profile.deactivate()
        for employee in Employee.objects.filter(user=profile.user, organization=organization):
            employee.status = 'inactive'
            employee.save()
        return Response({'message': 'Employee removed successfully'})
    
    @action(detail=False, methods=['get'])
    def list_employees(self, request):
        """
        List all employees in an organization that the user is a member of.
        
        Query params:
        - organization_id: required
        """
        organization_id = request.query_params.get('organization_id')
        if not organization_id:
            return _error('organization_id is required')
        organizations = Organization.objects.filter(id__in=self.get_member_organization_ids())
        organization = find_by_id(organizations, organization_id)
        if not organization:
            return _error('Organization not found', status.HTTP_404_NOT_FOUND)
        
        profiles = UserProfile.objects.filter(
            organization=organization,
            profile_type='employee'
        ).select_related('user', 'organization')
        employees = UserProfileSerializer(profiles, many=True).data
        return Response({'employees': employees, 'count': len(employees)})
