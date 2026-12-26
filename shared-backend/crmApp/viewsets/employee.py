"""
Employee ViewSet
"""

import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied

from crmApp.exceptions import handle_unexpected_errors
from crmApp.models import Employee, Issue, UserOrganization, UserProfile
from crmApp.serializers import (
    EmployeeSerializer,
    EmployeeCreateSerializer,
    EmployeeListSerializer,
)
from crmApp.services.employee_invitation import InvitationError, invite_employee
from crmApp.viewsets.mixins import ActionSerializerMixin, IssueListMixin, MemberResourceMixin

logger = logging.getLogger(__name__)


class EmployeeViewSet(ActionSerializerMixin, MemberResourceMixin, IssueListMixin, viewsets.ModelViewSet):
    """
    ViewSet for Employee management.
    Everyone in an organization can view its employees; changing them needs permission.
    """
    resource = 'employee'
    serializer_class = EmployeeSerializer
    serializer_classes = {'list': EmployeeListSerializer, 'create': EmployeeCreateSerializer}
    
    def get_queryset(self):
        """
        Employees in the organizations the user is an active member of.
        Query parameters: organization, status, department, search (name or email).
        """
        queryset = Employee.objects.filter(organization_id__in=self.get_member_organization_ids())
        params = self.request.query_params
        
        if params.get('organization'):
            try:
                queryset = queryset.filter(organization_id=params['organization'])
            except ValueError:  # Not a number
                return Employee.objects.none()
        
        if params.get('status'):
            queryset = queryset.filter(status=params['status'])
        
        if params.get('department'):
            queryset = queryset.filter(department=params['department'])
        
        search = params.get('search')
        if search:
            queryset = queryset.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(email__icontains=search)
            )
        
        return queryset.select_related(
            'user', 'manager', 'organization', 'role', 'user_profile'
        ).order_by('-created_at', 'first_name', 'last_name')
    
    def get_required_permission(self):
        return 'create' if self.action == 'invite' else super().get_required_permission()
    
    def perform_create(self, serializer):
        organization = self.get_own_organization()
        self.check_requested_organization(organization)
        serializer.save(organization=organization)
    
    def perform_update(self, serializer):
        employee = serializer.instance
        if (
            employee.user_id == self.request.user.id
            and serializer.validated_data.get('role', employee.role) != employee.role
        ):
            # Roles are for others to give, or everyone who may edit employees could give themselves all rights
            self.check_permission(self.request, 'role', 'update', employee.organization)
        serializer.save()
    
    @action(detail=True, methods=['get'])
    def issues(self, request, pk=None):
        """
        Issues in the employee's organization, or with ?assigned_only=true, those assigned to them.
        Other query parameters: status, priority, category.
        """
        employee = self.get_object()
        if request.query_params.get('assigned_only', 'false').lower() == 'true':
            issues = Issue.objects.filter(assigned_to=employee)
        else:
            issues = Issue.objects.filter(
                Q(assigned_to=employee) | Q(organization=employee.organization)
            )
        return self.get_issue_list(issues, filters=('status', 'priority', 'category'))
    
    @action(detail=True, methods=['get'])
    def assigned_issues(self, request, pk=None):
        """Issues assigned to this employee. Query parameter: status."""
        issues = Issue.objects.filter(assigned_to=self.get_object())
        return self.get_issue_list(issues, filters=('status',))
    
    @handle_unexpected_errors(error='Failed to delete employee: {e}', details=None)
    def destroy(self, request, *args, **kwargs):
        """
        Delete an employee and end their access to the organization.
        Their user account and other profiles stay.
        """
        instance = self.get_object()
        user = instance.user
        
        if user and user == request.user:
            raise PermissionDenied('You cannot delete your own employee record.')
        
        employee_id = instance.id
        employee_name = f"{instance.first_name} {instance.last_name}"
        
        with transaction.atomic():
            instance.delete()
            if user:
                self._end_access(user, instance.organization)
        logger.info(f"Deleted employee {employee_id} from organization {instance.organization_id}")
        
        return Response({
            'message': f'Employee {employee_name} has been deleted and removed from the organization.',
            'deleted_employee_id': employee_id
        }, status=status.HTTP_200_OK)
    
    @staticmethod
    def _end_access(user, organization):
        """Deactivate the user's membership of the organization and their employee profile there."""
        membership = UserOrganization.objects.filter(user=user, organization=organization).first()
        if membership:
            membership.is_active = False
            membership.left_at = timezone.now()
            membership.save()
        
        profile = UserProfile.objects.filter(
            user=user,
            profile_type='employee',
            organization=organization
        ).first()
        if profile:
            profile.deactivate()
            profile.organization = None
            profile.save()
    
    @action(detail=False, methods=['get'])
    def departments(self, request):
        """Get list of unique departments"""
        departments = Employee.objects.filter(
            organization_id__in=self.get_member_organization_ids(),
            department__isnull=False
        ).values_list('department', flat=True).distinct()
        
        return Response(list(departments))
    
    @action(detail=True, methods=['post'])
    def terminate(self, request, pk=None):
        """Terminate an employee"""
        employee = self.get_object()
        employee.status = 'inactive'
        employee.termination_date = request.data.get('termination_date')
        employee.save()
        
        return Response({
            'message': 'Employee terminated successfully.',
            'employee': EmployeeSerializer(employee).data
        })
    
    @action(detail=False, methods=['post'])
    def invite(self, request):
        """
        Invite a new or existing user to join the organization as an employee.
        If they have no account yet, the response contains their temporary password.
        """
        email = request.data.get('email')
        first_name = request.data.get('first_name')
        last_name = request.data.get('last_name')
        if not email or not first_name or not last_name:
            return Response(
                {'error': 'email, first_name, and last_name are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            invitation = invite_employee(
                self.get_own_organization(),
                email=email,
                first_name=first_name,
                last_name=last_name,
                phone=request.data.get('phone') or None,
                department=request.data.get('department') or None,
                job_title=request.data.get('job_title') or None,
                role_id=request.data.get('role_id') or None,
            )
        except Exception as e:
            logger.error(f"Error inviting employee: {e}", exc_info=not isinstance(e, InvitationError))
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        
        response_data = {
            'message': invitation.message,
            'employee': EmployeeSerializer(invitation.employee).data,
            'user_created': invitation.user_created
        }
        if invitation.temporary_password:
            response_data['temporary_password'] = invitation.temporary_password
            response_data['note'] = 'Send this password to the employee securely'
        else:
            response_data['note'] = 'User already had an account. They can login with their existing credentials.'
        
        return Response(response_data, status=status.HTTP_201_CREATED)
