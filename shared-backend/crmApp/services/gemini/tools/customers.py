"""Customers."""

from crmApp.models import Customer

from .base import ToolSet, integer, string, tool


class CustomerTools(ToolSet):

    def _customers(self):
        if self.role == 'customer':
            return Customer.objects.filter(user_id=self.user_context.get('user_id'))
        # Without an organization, this finds only customers that have none either
        return Customer.objects.filter(organization_id=self.org_id)

    @tool(
        "List customers in the organization. Returns customer names, emails, phones, and status.",
        permission='customer:read',
        status=string("Filter by status: active, inactive, prospect, vip (default: active)"),
        limit=integer("Maximum number to return (default: 10, max: 50)"),
    )
    def list_customers(self, status: str = "active", limit: int = 10):
        return [
            {
                "id": customer.id,
                "name": customer.name,
                "email": customer.email,
                "phone": customer.phone,
                "status": customer.status,
                "customer_type": customer.customer_type,
                "company_name": customer.company_name,
            }
            for customer in self._customers().filter(status=status)[:limit]
        ]

    @tool("Get the total number of customers in the organization", permission='customer:read')
    def get_customer_count(self):
        return self._customers().count()

    @tool(
        "Create a new customer in the CRM",
        permission='customer:create',
        name=string("Customer name (required)"),
        email=string("Email address (required)"),
        phone=string("Phone number (optional)"),
        customer_type=string("Type: individual or business (default: individual)"),
        company_name=string("Company name for business customers (optional)"),
    )
    def create_customer(self, name: str, email: str, phone: str = "", customer_type: str = "individual", company_name: str = ""):
        customer = Customer.objects.create(
            organization_id=self.org_id,
            name=name,
            email=email,
            phone=phone or "",
            customer_type=customer_type,
            company_name=company_name or "",
            status="active",
        )
        return {
            "success": True,
            "id": customer.id,
            "name": customer.name,
            "message": f"Customer '{name}' created successfully",
        }

    @tool(
        "Get detailed information about a specific customer",
        permission='customer:read',
        customer_id=integer("Customer ID"),
    )
    def get_customer(self, customer_id: int):
        try:
            customer = self._customers().get(id=customer_id)
        except Customer.DoesNotExist:
            return {"error": "Customer not found"}
        return {
            "id": customer.id,
            "name": customer.name,
            "email": customer.email,
            "phone": customer.phone,
            "status": customer.status,
            "customer_type": customer.customer_type,
            "company_name": customer.company_name,
            "address": customer.address,
            "city": customer.city,
            "country": customer.country,
        }

    @tool(
        "Update an existing customer's information",
        permission='customer:update',
        customer_id=integer("Customer ID (required)"),
        name=string("New name (optional)"),
        email=string("New email (optional)"),
        phone=string("New phone (optional)"),
        status=string("New status: active, inactive, prospect, vip (optional)"),
    )
    def update_customer(self, customer_id: int, name: str = None, email: str = None, phone: str = None, status: str = None):
        try:
            customer = self._customers().get(id=customer_id)
        except Customer.DoesNotExist:
            return {"error": "Customer not found"}
        if name:
            customer.name = name
        if email:
            customer.email = email
        if phone is not None:
            customer.phone = phone
        if status:
            customer.status = status
        customer.save()
        return {
            "success": True,
            "id": customer.id,
            "name": customer.name,
            "message": f"Customer '{customer.name}' updated successfully",
        }

    @tool(
        "Delete a customer from the CRM",
        permission='customer:delete',
        customer_id=integer("Customer ID to delete"),
    )
    def delete_customer(self, customer_id: int):
        try:
            customer = self._customers().get(id=customer_id)
        except Customer.DoesNotExist:
            return {"error": "Customer not found"}
        name = customer.name
        customer.remove_from(customer.organization)
        return {
            "success": True,
            "message": f"Customer '{name}' deleted successfully",
        }
