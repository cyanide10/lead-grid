"""Vendors."""

from crmApp.models import CustomerOrganization, Vendor

from .base import ToolSet, integer, string, tool


class VendorTools(ToolSet):

    def _vendors_of_customer(self):
        """The vendors in the organizations a customer belongs to."""
        organizations = CustomerOrganization.objects.filter(customer__user_id=self.user_context.get('user_id'))
        return Vendor.objects.filter(organization_id__in=organizations.values_list('organization_id', flat=True))

    @tool(
        "List vendors accessible to the user. For customers, shows vendors they are associated with. For vendors/employees, shows vendors in their organization.",
        permission='vendor:read',
        status=string("Filter by status: active, inactive (default: active)"),
        limit=integer("Maximum number to return (default: 20)"),
    )
    def list_vendors(self, status: str = "active", limit: int = 20):
        if self.role == 'customer':
            vendors = self._vendors_of_customer()
        elif self.org_id:
            vendors = Vendor.objects.filter(organization_id=self.org_id)
        else:
            return {"error": "No organization context found"}

        if status and status.lower() != "all":
            vendors = vendors.filter(status=status.lower())

        return [
            {
                "id": vendor.id,
                "name": vendor.name,
                "email": vendor.email or "",
                "phone": vendor.phone or "",
                "contact_person": vendor.contact_person or "",
                "vendor_type": vendor.vendor_type or "",
                "status": vendor.status,
            }
            for vendor in vendors.order_by('name')[:limit]
        ]

    @tool(
        "Get detailed information about a specific vendor by ID. Customers can only access vendors they are associated with.",
        permission='vendor:read',
        vendor_id=integer("Vendor ID (required)"),
    )
    def get_vendor(self, vendor_id: int):
        if self.role == 'customer':
            vendors = self._vendors_of_customer()
        elif self.org_id:
            vendors = Vendor.objects.filter(organization_id=self.org_id)
        else:
            vendors = Vendor.objects.all()

        try:
            vendor = vendors.get(id=vendor_id)
        except Exception as e:
            return {"error": f"Vendor not found or access denied: {e}"}
        return {
            "id": vendor.id,
            "name": vendor.name,
            "email": vendor.email or "",
            "phone": vendor.phone or "",
            "contact_person": vendor.contact_person or "",
            "vendor_type": vendor.vendor_type or "",
            "status": vendor.status,
            "address": vendor.address or "",
            "city": vendor.city or "",
            "country": vendor.country or "",
            "website": vendor.website or "",
        }
