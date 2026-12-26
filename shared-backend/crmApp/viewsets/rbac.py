"""
RBAC ViewSets
"""

import logging

from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.utils.text import slugify
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from crmApp.models import (
    Employee,
    Organization,
    Permission,
    Role,
    RolePermission,
    User,
    UserOrganization,
    UserRole,
)
from crmApp.serializers import (
    PermissionSerializer,
    RoleSerializer,
    RoleCreateSerializer,
    UserRoleSerializer,
)
from crmApp.services import RBACService
from crmApp.viewsets.mixins import MemberResourceMixin

logger = logging.getLogger(__name__)


class RoleManagementMixin(MemberResourceMixin):
    """
    Everyone in an organization can view its roles and permissions.
    Changing them, and who has which role, needs permission for roles.
    """
    resource = 'role'
    
    def get_managed_organizations(self):
        """Those of the user's organizations where they may update roles"""
        return [
            organization
            for organization in Organization.objects.filter(id__in=self.get_member_organization_ids())
            if RBACService.check_permission(self.request.user, organization, 'role', 'update')
        ]


class PermissionViewSet(RoleManagementMixin, viewsets.ModelViewSet):
    """
    ViewSet for Permission management.
    Vendors can create custom permissions for their organization.
    """
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Permission.objects.filter(organization_id__in=self.get_member_organization_ids())
    
    def perform_create(self, serializer):
        serializer.save(organization=self.get_own_organization())
    
    @action(detail=False, methods=['get'])
    def by_resource(self, request):
        """Group permissions by resource"""
        grouped = {}
        for permission in PermissionSerializer(self.get_queryset(), many=True).data:
            grouped.setdefault(permission['resource'], []).append(permission)
        return Response(grouped)
    
    @action(detail=False, methods=['get'])
    def available_resources(self, request):
        """Get list of available resources"""
        organization = self.get_member_organization()
        return Response({
            'resources': RBACService.get_available_resources(organization) if organization else []
        })
    
    @action(detail=False, methods=['get'])
    def available_actions(self, request):
        """Get list of available actions, optionally filtered by resource"""
        organization = self.get_member_organization()
        resource = request.query_params.get('resource')
        return Response({
            'actions': RBACService.get_available_actions(organization, resource) if organization else []
        })
    
    @action(detail=False, methods=['get'])
    def debug_context(self, request):
        """Debug endpoint to check user's organization context and permissions"""
        user = request.user
        memberships = UserOrganization.objects.filter(user=user).select_related('organization')
        permissions = self.get_queryset()
        
        return Response({
            'user': {
                'id': user.id,
                'email': user.email,
                'full_name': user.full_name,
            },
            'organizations': [
                {
                    'id': membership.organization.id,
                    'name': membership.organization.name,
                    'slug': membership.organization.slug,
                    'is_active': membership.is_active,
                    'is_owner': membership.is_owner,
                    'permissions_count': membership.organization.permissions.count(),
                }
                for membership in memberships
            ],
            'permissions_count': permissions.count(),
            'sample_permissions': [
                {
                    'id': permission.id,
                    'resource': permission.resource,
                    'action': permission.action,
                    'description': permission.description,
                    'organization_id': permission.organization_id,
                }
                for permission in permissions[:10]
            ]
        })
    
    @action(detail=False, methods=['post'])
    def fix_missing_permissions(self, request):
        """Create the default permissions for those of the user's organizations that have none"""
        results = []
        total_created = 0
        
        for organization in self.get_managed_organizations():
            result = {
                'organization_id': organization.id,
                'organization_name': organization.name,
            }
            existing_count = organization.permissions.count()
            if existing_count:
                result.update(existing_permissions=existing_count, status='skipped')
            else:
                RBACService.create_default_permissions(organization)
                created_count = organization.permissions.count()
                total_created += created_count
                result.update(permissions_created=created_count, status='created')
            results.append(result)
        
        return Response({
            'message': f'Successfully created {total_created} permissions',
            'total_created': total_created,
            'organizations': results
        })


class RoleViewSet(RoleManagementMixin, viewsets.ModelViewSet):
    """
    ViewSet for Role management.
    Vendors can create custom roles and assign permissions.
    """
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticated]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return RoleCreateSerializer
        return RoleSerializer
    
    def get_queryset(self):
        """
        Roles in the organizations the user is a member of.
        Query parameters: is_active, organization, search (name or description).
        """
        organization_ids = self.get_member_organization_ids()
        queryset = Role.objects.filter(
            organization_id__in=organization_ids
        ).prefetch_related('role_permissions__permission')
        params = self.request.query_params
        
        if params.get('is_active') is not None:
            queryset = queryset.filter(is_active=params['is_active'].lower() in ('true', '1', 'yes'))
        
        # Ignored if it isn't one of the user's organizations
        if params.get('organization') in {str(organization_id) for organization_id in organization_ids}:
            queryset = queryset.filter(organization_id=params['organization'])
        
        if params.get('search'):
            queryset = queryset.filter(
                Q(name__icontains=params['search']) | Q(description__icontains=params['search'])
            )
        
        return queryset
    
    def perform_create(self, serializer):
        """Create role for user's organization"""
        organization = self.get_own_organization()
        
        # The slug has to be unique within the organization
        base_slug = slug = slugify(serializer.validated_data.get('name'))
        counter = 1
        while Role.objects.filter(organization=organization, slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1
        
        serializer.save(organization=organization, slug=slug)
    
    def create(self, request, *args, **kwargs):
        """Override create to return full role object"""
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
        except Exception as e:
            logger.error(f"Error creating role: {str(e)}", exc_info=True)
            return Response(
                {'error': f'Failed to create role: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        return Response(RoleSerializer(serializer.instance).data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['post'])
    def assign_permission(self, request, pk=None):
        """Assign a permission to a role"""
        role = self.get_object()
        permission_id = request.data.get('permission_id')
        
        if not permission_id:
            return Response(
                {'error': 'permission_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            permission = Permission.objects.get(
                id=permission_id,
                organization=role.organization
            )
            
            role_perm, created = RolePermission.objects.get_or_create(
                role=role,
                permission=permission
            )
            
            return Response({
                'message': 'Permission assigned successfully.',
                'created': created
            })
        except Permission.DoesNotExist:
            return Response(
                {'error': 'Permission not found'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    @action(detail=True, methods=['post'])
    def remove_permission(self, request, pk=None):
        """Remove a permission from a role"""
        role = self.get_object()
        permission_id = request.data.get('permission_id')
        
        if not permission_id:
            return Response(
                {'error': 'permission_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        deleted_count, _ = RolePermission.objects.filter(
            role=role,
            permission_id=permission_id
        ).delete()
        
        return Response({
            'message': 'Permission removed successfully.',
            'removed': deleted_count > 0
        })
    
    @action(detail=True, methods=['post'])
    @transaction.atomic
    def update_permissions(self, request, pk=None):
        """
        Update all permissions for a role at once.
        Replaces existing permissions with new set.
        """
        try:
            role = self.get_object()
        except Http404:
            return self._role_not_found()
        
        permission_ids = request.data.get('permission_ids', [])
        
        if not isinstance(permission_ids, list):
            return Response(
                {'error': 'permission_ids must be a list'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            permission_ids = {int(permission_id) for permission_id in permission_ids if permission_id is not None}
        except (ValueError, TypeError) as e:
            return Response(
                {'error': f'Invalid permission_ids format: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        permissions = Permission.objects.filter(id__in=permission_ids, organization=role.organization)
        invalid_ids = list(permission_ids - {permission.id for permission in permissions})
        if invalid_ids:
            return Response(
                {
                    'error': f'Some permission IDs do not belong to this organization: {invalid_ids}',
                    'invalid_ids': invalid_ids
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        RolePermission.objects.filter(role=role).delete()
        for permission in permissions:
            RolePermission.objects.create(role=role, permission=permission)
        
        return Response({
            'message': f'Updated {len(permissions)} permissions for role.',
            'permission_count': len(permissions)
        })
    
    def _role_not_found(self):
        return Response({
            'error': 'Role not found',
            'detail': 'The role does not exist or you do not have access to it.'
        }, status=status.HTTP_404_NOT_FOUND)
    
    @action(detail=False, methods=['post'])
    @transaction.atomic
    def ensure_all_roles_have_permissions(self, request):
        """
        Ensure all roles in the user's organization have at least basic permissions.
        This is a bulk operation to assign default permissions to roles without any.
        """
        roles = Role.objects.filter(
            organization__in=self.get_managed_organizations(),
            is_active=True,
            role_permissions__isnull=True
        ).select_related('organization')
        if not roles:
            return Response({
                'message': 'All roles already have permissions assigned',
                'roles_updated': 0
            })
        
        details = []
        for role in roles:
            permissions = role.organization.permissions.filter(
                resource__in=['customer', 'activity', 'issue'],
                action__in=['read', 'create', 'update']
            )
            for permission in permissions:
                RolePermission.objects.create(role=role, permission=permission)
            details.append({
                'role_id': role.id,
                'role_name': role.name,
                'permissions_assigned': len(permissions)
            })
        
        return Response({
            'message': f'Assigned permissions to {len(details)} role(s)',
            'roles_updated': len(details),
            'total_permissions_assigned': sum(role['permissions_assigned'] for role in details),
            'details': details
        })
    
    @action(detail=True, methods=['get'])
    def permissions(self, request, pk=None):
        """Get all permissions for this role"""
        try:
            role = self.get_object()
        except Http404:
            return self._role_not_found()
        
        permissions = Permission.objects.filter(
            role_permissions__role=role
        )
        serializer = PermissionSerializer(permissions, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def users(self, request, pk=None):
        """Get all users assigned to this role"""
        role = self.get_object()
        
        # Users from UserRole
        user_roles = UserRole.objects.filter(
            role=role,
            is_active=True
        ).select_related('user')
        
        # Users from Employee.role
        employees = Employee.objects.filter(
            role=role,
            status='active'
        ).select_related('user')
        
        user_data = []
        
        # Add UserRole assignments
        for ur in user_roles:
            user_data.append({
                'id': ur.user.id,
                'email': ur.user.email,
                'full_name': ur.user.full_name,
                'source': 'user_role',
                'assigned_at': ur.assigned_at
            })
        
        # Add Employee role assignments
        for emp in employees:
            if emp.user:
                user_data.append({
                    'id': emp.user.id,
                    'email': emp.user.email,
                    'full_name': emp.user.full_name,
                    'source': 'employee_role',
                    'employee_code': emp.code
                })
        
        return Response({'users': user_data})


class UserRoleViewSet(RoleManagementMixin, viewsets.ModelViewSet):
    """
    ViewSet for UserRole management.
    Vendors can assign additional roles to employees beyond their primary role.
    """
    queryset = UserRole.objects.all()
    serializer_class = UserRoleSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Filter user roles by organization"""
        return UserRole.objects.filter(
            organization_id__in=self.get_member_organization_ids()
        ).select_related('user', 'role', 'assigned_by')
    
    def get_required_permission(self):
        return 'update' if super().get_required_permission() else None
    
    def perform_create(self, serializer):
        """Create user role assignment"""
        serializer.save(organization=self.get_own_organization(), assigned_by=self.request.user)
    
    @action(detail=False, methods=['post'])
    @transaction.atomic
    def bulk_assign(self, request):
        """
        Assign a role to multiple users at once.
        Expects: {role_id: int, user_ids: [int, ...]}
        """
        role_id = request.data.get('role_id')
        user_ids = request.data.get('user_ids', [])
        
        if not role_id or not isinstance(user_ids, list):
            return Response(
                {'error': 'role_id and user_ids (list) are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        organization = self.get_own_organization()
        try:
            role = Role.objects.get(
                id=role_id,
                organization=organization
            )
        except Role.DoesNotExist:
            return Response(
                {'error': 'Role not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        created_count = 0
        skipped_count = 0
        
        for user_id in user_ids:
            try:
                user = User.objects.get(id=user_id)
                _, created = UserRole.objects.get_or_create(
                    user=user,
                    role=role,
                    organization=organization,
                    defaults={'assigned_by': request.user}
                )
                if created:
                    created_count += 1
                else:
                    skipped_count += 1
            except User.DoesNotExist:
                skipped_count += 1
        
        return Response({
            'message': f'Assigned role to {created_count} users.',
            'created': created_count,
            'skipped': skipped_count
        })
    
    @action(detail=False, methods=['post'])
    @transaction.atomic
    def bulk_remove(self, request):
        """
        Remove a role from multiple users at once.
        Expects: {role_id: int, user_ids: [int, ...]}
        """
        role_id = request.data.get('role_id')
        user_ids = request.data.get('user_ids', [])
        
        if not role_id or not isinstance(user_ids, list):
            return Response(
                {'error': 'role_id and user_ids (list) are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        organization = self.get_own_organization()
        deleted_count, _ = UserRole.objects.filter(
            role_id=role_id,
            user_id__in=user_ids,
            organization=organization
        ).delete()
        
        return Response({
            'message': f'Removed role from {deleted_count} users.',
            'removed': deleted_count
        })
    
    @action(detail=False, methods=['get'])
    def by_role(self, request):
        """
        Get all user role assignments for a specific role.
        Query param: role_id
        """
        role_id = request.query_params.get('role_id')
        
        if not role_id:
            return Response(
                {'error': 'role_id query parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        organization = self.get_member_organization()
        if not organization:
            return Response(
                {'error': 'User must belong to an organization'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user_roles = UserRole.objects.filter(
            role_id=role_id,
            organization=organization,
            is_active=True
        ).select_related('user', 'role', 'assigned_by')
        
        serializer = self.get_serializer(user_roles, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def by_user(self, request):
        """
        Get all role assignments for a specific user.
        Query param: user_id
        """
        user_id = request.query_params.get('user_id')
        
        if not user_id:
            return Response(
                {'error': 'user_id query parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        organization = self.get_member_organization()
        if not organization:
            return Response(
                {'error': 'User must belong to an organization'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user_roles = UserRole.objects.filter(
            user_id=user_id,
            organization=organization,
            is_active=True
        ).select_related('user', 'role', 'assigned_by')
        
        # Also get the employee's primary role if exists
        employee_role = None
        try:
            employee = Employee.objects.get(
                user_id=user_id,
                organization=organization,
                status='active'
            )
            if employee.role:
                employee_role = {
                    'id': employee.role.id,
                    'name': employee.role.name,
                    'slug': employee.role.slug,
                    'is_primary': True
                }
        except Employee.DoesNotExist:
            pass
        
        serializer = self.get_serializer(user_roles, many=True)
        
        return Response({
            'user_roles': serializer.data,
            'primary_role': employee_role
        })
    
    @action(detail=False, methods=['post'])
    def toggle_active(self, request):
        """
        Activate or deactivate a user role assignment.
        Expects: {user_role_id: int, is_active: bool}
        """
        user_role_id = request.data.get('user_role_id')
        is_active = request.data.get('is_active')
        
        if user_role_id is None or is_active is None:
            return Response(
                {'error': 'user_role_id and is_active are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user_role = self.get_queryset().get(id=user_role_id)
            self.check_object_permissions(request, user_role)
            user_role.is_active = is_active
            user_role.save(update_fields=['is_active'])
            
            return Response({
                'message': f'User role {"activated" if is_active else "deactivated"} successfully.',
                'is_active': user_role.is_active
            })
        except UserRole.DoesNotExist:
            return Response(
                {'error': 'User role assignment not found'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    @action(detail=False, methods=['get'])
    def my_roles(self, request):
        """Get roles for current user"""
        roles = UserRole.objects.filter(
            user=request.user,
            is_active=True
        )
        serializer = self.get_serializer(roles, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def user_permissions(self, request):
        """
        Get all permissions for a user in an organization that the current user is a member of.
        Uses RBACService.get_user_permissions for proper permission calculation.
        
        Query params:
            - user_id (required): User ID
            - organization_id (required): Organization ID
        
        Returns:
            {
                "permissions": [
                    {"id": 1, "resource": "customers", "action": "read", "description": "..."},
                    ...
                ],
                "roles": [...]
            }
        """
        user_id = request.query_params.get('user_id')
        organization_id = request.query_params.get('organization_id')
        
        if not user_id or not organization_id:
            return Response(
                {'error': 'user_id and organization_id query parameters are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user = User.objects.get(id=user_id)
            organization = Organization.objects.filter(
                id__in=self.get_member_organization_ids()
            ).get(id=organization_id)
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Organization.DoesNotExist:
            return Response(
                {'error': 'Organization not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        return Response({
            'permissions': RBACService.get_user_permissions(user, organization),
            'roles': RoleSerializer(RBACService.get_user_roles(user, organization), many=True).data,
        })
