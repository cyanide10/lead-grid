"""
User permissions and context ViewSet
"""

from collections import defaultdict

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.models import Employee, Organization
from crmApp.utils import PermissionChecker
from crmApp.utils.queries import find_by_id


class UserContextViewSet(viewsets.ViewSet):
    """
    ViewSet for user context and permissions.
    Provides endpoints to get current user's permissions and context.
    """
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def permissions(self, request):
        """
        Get user's permissions for a specific organization.
        
        Query params:
            - organization (required): Organization ID
        
        Returns:
            {
                "organization_id": 1,
                "organization_name": "Acme",
                "is_owner": false,
                "is_employee": true,
                "role": "Support",
                "role_id": 2,
                "permissions": [
                    "customer.create",
                    "customer.read",
                    "deal.read"
                ],
                "grouped_permissions": {
                    "customer": ["create", "read"],
                    "deal": ["read"]
                }
            }
        """
        organization_id = request.query_params.get('organization')
        if not organization_id:
            return Response(
                {'error': 'organization parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        organization = find_by_id(Organization.objects, organization_id)
        if not organization:
            return self._organization_not_found()
        
        checker = PermissionChecker(request.user, organization)
        permissions = checker.get_all_permissions()
        grouped_permissions = defaultdict(list)
        for permission in permissions:
            resource, name = permission.split('.', 1)
            grouped_permissions[resource].append(name)
        
        employee = Employee.objects.filter(
            user=request.user,
            organization=organization,
            status='active'
        ).select_related('role').first()
        role = employee.role if employee else None
        
        return Response({
            'organization_id': organization.id,
            'organization_name': organization.name,
            'is_owner': checker.is_owner(),
            'is_employee': employee is not None,
            'role': role.name if role else None,
            'role_id': role.id if role else None,
            'permissions': permissions,
            'grouped_permissions': grouped_permissions,
        })
    
    @action(detail=False, methods=['post'])
    def check_permission(self, request):
        """
        Check if user has specific permission(s).
        
        Request body:
            {
                "organization": 1,
                "resource": "customer",
                "action": "create"
            }
        
        OR
        
            {
                "organization": 1,
                "permissions": ["customer.create", "customer.read"]
            }
        
        Returns:
            {
                "has_permission": true,
                "permission": "customer.create"
            }
        
        OR for multiple permissions:
            {
                "permissions_check": {
                    "customer.create": true,
                    "customer.read": true,
                    "customer.delete": false
                }
            }
        """
        organization_id = request.data.get('organization')
        if not organization_id:
            return Response({'error': 'organization is required'}, status=status.HTTP_400_BAD_REQUEST)
        organization = find_by_id(Organization.objects, organization_id)
        if not organization:
            return self._organization_not_found()
        
        checker = PermissionChecker(request.user, organization)
        
        resource = request.data.get('resource')
        name = request.data.get('action')
        if resource and name:
            return Response({
                'has_permission': checker.has_permission(resource, name),
                'permission': f'{resource}.{name}'
            })
        
        permissions = request.data.get('permissions', [])
        if not permissions:
            return Response(
                {'error': 'Either resource+action or permissions array is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        return Response({
            'permissions_check': {
                permission: checker.has_any_permission([permission]) for permission in permissions
            }
        })
    
    def _organization_not_found(self):
        return Response({'error': 'Organization not found'}, status=status.HTTP_404_NOT_FOUND)
