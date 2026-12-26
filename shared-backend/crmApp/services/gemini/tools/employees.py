"""People: the organization's employees, and the user who is chatting."""

from crmApp.models import Employee

from .base import ToolSet, integer, string, tool


class EmployeeTools(ToolSet):

    @tool(
        "List employees in the organization. Returns employee names, emails, designations, and departments.",
        permission='employee:read',
        status=string("Filter by status: active, inactive (default: active)"),
        limit=integer("Maximum number to return (default: 20)"),
    )
    def list_employees(self, status: str = "active", limit: int = 20):
        if not self.org_id:
            return {"error": "No organization context found"}

        employees = Employee.objects.filter(organization_id=self.org_id)
        if status and status.lower() != "all":
            employees = employees.filter(status=status.lower())

        return [
            {
                "id": employee.id,
                "name": f"{employee.first_name} {employee.last_name}",
                "email": employee.email,
                "phone": employee.phone or "",
                "job_title": employee.job_title or "",
                "department": employee.department or "",
                "status": employee.status,
                "employment_type": employee.employment_type,
            }
            for employee in employees.order_by('-created_at')[:limit]
        ]

    @tool(
        "Get detailed information about a specific employee by ID",
        permission='employee:read',
        employee_id=integer("Employee ID (required)"),
    )
    def get_employee(self, employee_id: int):
        try:
            employee = Employee.objects.get(id=employee_id, organization_id=self.org_id)
        except Exception as e:
            return {"error": f"Employee not found: {e}"}
        return {
            "id": employee.id,
            "name": f"{employee.first_name} {employee.last_name}",
            "email": employee.email,
            "phone": employee.phone or "",
            "job_title": employee.job_title or "",
            "department": employee.department or "",
            "employment_type": employee.employment_type,
            "status": employee.status,
            "hire_date": str(employee.hire_date) if employee.hire_date else None,
            "address": employee.address or "",
            "city": employee.city or "",
            "country": employee.country or "",
        }

    @tool("Get information about the current logged-in user, including their role, organization, and permissions")
    def get_current_user_context(self):
        user_id = self.user_context.get('user_id')
        role = self.user_context.get('role', '')
        permissions = self.user_context.get('permissions', [])

        # Vendors get their access from their role, so a count of 0 would be misleading
        if role != 'vendor':
            access = f"{len(permissions)} active permissions"
        elif permissions:
            access = f"Full access (vendor role) - {len(permissions)} explicit permissions"
        else:
            access = "Full access (vendor role - all permissions granted)"

        return {
            "user_id": user_id,
            "organization_id": self.org_id,
            "role": role,
            "permissions_count": len(permissions),
            "permissions": permissions,
            "message": f"You are logged in as user ID {user_id} with role '{role}' in organization {self.org_id}. You currently have {access}.",
        }
