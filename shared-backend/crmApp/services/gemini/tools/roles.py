"""Staff access: inviting employees, roles and permissions."""

import logging
from typing import List, Optional

from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify

from crmApp.models import Employee, Organization, Permission, Role, RolePermission, UserRole
from crmApp.services.employee_invitation import InvitationError, invite_employee

from .base import ToolSet, boolean, integer, integer_list, string, tool

logger = logging.getLogger(__name__)

NO_ORGANIZATION = "No organization context found"


class RoleTools(ToolSet):

    @tool(
        "Invite a new or existing employee to join the organization. Creates user account if needed and sets up employee profile.",
        permission='employee:create',
        email=string("Employee email address (required)"),
        first_name=string("Employee first name (required)"),
        last_name=string("Employee last name (required)"),
        phone=string("Employee phone number (optional)"),
        department=string("Employee department (optional)"),
        job_title=string("Employee job title (optional)"),
        role_id=integer("Role ID to assign to employee (optional)"),
    )
    def invite_employee(
        self,
        email: str,
        first_name: str,
        last_name: str,
        phone: Optional[str] = None,
        department: Optional[str] = None,
        job_title: Optional[str] = None,
        role_id: Optional[int] = None,
    ):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}
        if role_id and not Role.objects.filter(id=role_id, organization_id=self.org_id).exists():
            return {"error": f"Role with ID {role_id} not found in your organization"}

        try:
            invitation = invite_employee(
                Organization.objects.get(id=self.org_id),
                email=email,
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                department=department,
                job_title=job_title,
                role_id=role_id or None,
                hire_date=timezone.now().date(),
            )
        except InvitationError as e:
            return {"error": str(e)}
        except Exception as e:
            logger.error(f"Error inviting employee: {e}", exc_info=True)
            return {"error": f"Failed to invite employee: {e}"}

        employee = invitation.employee
        return {
            "success": True,
            "message": invitation.message,
            "employee": {
                "id": employee.id,
                "name": f"{employee.first_name} {employee.last_name}",
                "email": employee.email,
                "job_title": employee.job_title,
                "department": employee.department,
                "role_id": employee.role_id,
            },
            "user_created": invitation.user_created,
        }

    @tool(
        "List roles in the organization. Useful for finding role IDs to assign to employees.",
        permission='role:read',
        is_active=boolean("Filter by active status (optional)"),
        search=string("Search by role name or description (optional)"),
        limit=integer("Maximum number of results (default: 20, max: 100)"),
    )
    def list_roles(self, is_active: Optional[bool] = None, search: Optional[str] = None, limit: int = 20):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}

        roles = Role.objects.filter(organization_id=self.org_id)
        if is_active is not None:
            roles = roles.filter(is_active=is_active)
        if search:
            roles = roles.filter(Q(name__icontains=search) | Q(description__icontains=search))

        return [
            {
                "id": role.id,
                "name": role.name,
                "description": role.description,
                "is_active": role.is_active,
                "permission_count": role.role_permissions.count(),
            }
            for role in roles[:limit]
        ]

    @tool(
        "Create a new role in the organization. Roles define sets of permissions that can be assigned to employees.",
        permission='role:create',
        name=string("Role name (required)"),
        description=string("Role description (optional)"),
        permission_ids=integer_list("List of permission IDs to assign to the role (optional, can be added later)"),
    )
    def create_role(self, name: str, description: Optional[str] = None, permission_ids: Optional[List[int]] = None):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}

        roles = Role.objects.filter(organization_id=self.org_id)
        slug = base_slug = slugify(name)
        counter = 1
        while roles.filter(slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1

        role = Role.objects.create(
            organization_id=self.org_id,
            name=name,
            slug=slug,
            description=description,
            is_system_role=False,
            is_active=True,
        )
        self._grant(role, permission_ids or [])
        return {
            "success": True,
            "message": f"Role '{name}' created successfully",
            "role": {
                "id": role.id,
                "name": role.name,
                "description": role.description,
                "permission_count": role.role_permissions.count(),
            },
        }

    @tool(
        "Assign permissions to a role. Use list_permissions first to find permission IDs. Existing permissions are preserved.",
        permission='role:update',
        role_id=integer("Role ID (required)"),
        permission_ids=integer_list("List of permission IDs to assign (required)"),
    )
    def assign_permissions_to_role(self, role_id: int, permission_ids: List[int]):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}

        role = Role.objects.get(id=role_id, organization_id=self.org_id)
        granted = self._grant(role, permission_ids)
        return {
            "success": True,
            "message": f"Assigned {granted} permission(s) to role '{role.name}'",
            "role": {
                "id": role.id,
                "name": role.name,
                "permission_count": role.role_permissions.count(),
            },
        }

    @tool(
        "Assign a role to an employee. This updates the employee's primary role. Use list_roles to find role IDs and list_employees to find employee IDs.",
        permission='employee:update',
        employee_id=integer("Employee ID (required)"),
        role_id=integer("Role ID to assign (required)"),
    )
    def assign_role_to_employee(self, employee_id: int, role_id: int):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}

        employee = Employee.objects.get(id=employee_id, organization_id=self.org_id)
        role = Role.objects.get(id=role_id, organization_id=self.org_id)
        if employee.user_id == self.user_context.get('user_id'):
            # As in EmployeeViewSet: roles are for others to give
            denied = self.permission_error('role', 'update')
            if denied:
                return denied
        employee.role = role
        employee.save()
        UserRole.objects.get_or_create(
            user=employee.user,
            role=role,
            organization_id=self.org_id,
            defaults={'assigned_by_id': self.user_context.get('user_id'), 'is_active': True},
        )
        name = f"{employee.first_name} {employee.last_name}"
        return {
            "success": True,
            "message": f"Role '{role.name}' assigned to employee {name}",
            "employee": {
                "id": employee.id,
                "name": name,
                "role_id": employee.role_id,
                "role_name": role.name,
            },
        }

    @tool(
        "List available permissions in the organization. Use this to find permission IDs when creating roles or assigning permissions. Permissions are in the format 'resource:action' (e.g., 'customer:read', 'deal:create').",
        permission='role:read',
        resource=string("Filter by resource (e.g., 'customer', 'deal', 'activity') (optional)"),
        action=string("Filter by action (e.g., 'create', 'read', 'update', 'delete') (optional)"),
        limit=integer("Maximum number of results (default: 100, max: 200)"),
    )
    def list_permissions(self, resource: Optional[str] = None, action: Optional[str] = None, limit: int = 100):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}

        permissions = Permission.objects.filter(organization_id=self.org_id)
        if resource:
            permissions = permissions.filter(resource=resource)
        if action:
            permissions = permissions.filter(action=action)

        return [
            {
                "id": permission.id,
                "resource": permission.resource,
                "action": permission.action,
                "description": permission.description,
                "full_permission": f"{permission.resource}:{permission.action}",
            }
            for permission in permissions[:limit]
        ]

    def _grant(self, role, permission_ids):
        """Give the role these permissions, as far as they belong to the organization. Returns how many were new."""
        granted = 0
        for permission in Permission.objects.filter(id__in=permission_ids, organization_id=self.org_id):
            _, created = RolePermission.objects.get_or_create(role=role, permission=permission)
            granted += created
        return granted
