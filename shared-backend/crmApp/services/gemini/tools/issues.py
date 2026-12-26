"""Issues (support tickets)."""

import logging

from crmApp.models import Customer, Issue, Organization, User, Vendor
from crmApp.services.issue_tracking import publish_changes, publish_issue, resolve_issue

from .base import ToolSet, integer, string, tool

logger = logging.getLogger(__name__)

NO_ORGANIZATION = "No organization context found. Please ensure you're logged in."


def _find_organization_id(queryset, name, kind, id_field):
    """
    Find the organization behind an organization's or vendor's name, by exact
    name or else by a part of it.

    Returns:
        (organization id, None), or (None, error message) unless exactly one matches.
    """
    matches = list(queryset.filter(name__iexact=name))
    if len(matches) > 1:
        names = ', '.join(f"{match.name} (ID: {getattr(match, id_field)})" for match in matches)
        return None, f"Multiple {kind}s found with exact name '{name}': {names}. Please use organization_id instead."

    if not matches:
        matches = list(queryset.filter(name__icontains=name))
        if len(matches) > 1:
            names = ', '.join(match.name for match in matches)
            return None, f"Multiple {kind}s found matching '{name}': {names}. Please be more specific."
        if not matches:
            return None, f"{kind.capitalize()} '{name}' not found. Use list_my_vendors_for_issues to see available {kind}s."

    return getattr(matches[0], id_field), None


class IssueTools(ToolSet):

    def _issues(self):
        if self.role == 'customer':
            return Issue.objects.filter(raised_by_customer__user_id=self.user_context.get('user_id'))
        return Issue.objects.filter(organization_id=self.org_id)

    @tool(
        "List issues/tickets in the user's organization. Organization ID is automatically determined from user context. Returns all issues by default unless status filter is specified. Use this function when user asks about 'my issues', 'show issues', 'list issues', 'open issues', etc.",
        permission='issue:read',
        status=string("Optional filter by status: open, in_progress, resolved, closed, or 'all' for all statuses (default: all if not specified)"),
        priority=string("Optional filter by priority: low, medium, high, urgent"),
        limit=integer("Maximum number to return (default: 20, max: 100)"),
    )
    def list_issues(self, status: str = None, priority: str = None, limit: int = 20):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}

        issues = self._issues()
        if status and status.lower() != "all":
            issues = issues.filter(status=status.lower())
        if priority:
            issues = issues.filter(priority=priority.lower())

        return [
            {
                "id": issue.id,
                "title": issue.title,
                "priority": issue.priority,
                "status": issue.status,
                "category": issue.category,
                "vendor_name": issue.vendor.name if issue.vendor else None,
                "customer_name": issue.raised_by_customer.name if issue.raised_by_customer else None,
                "created_at": str(issue.created_at),
            }
            for issue in issues.select_related('vendor', 'raised_by_customer').order_by('-created_at')[:limit]
        ]

    @tool(
        "Get detailed information about a specific issue by ID. Organization ID is automatically determined from user context.",
        permission='issue:read',
        issue_id=integer("Issue ID (required)"),
    )
    def get_issue(self, issue_id: int):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}
        try:
            issue = self._issues().select_related('raised_by_customer').get(id=issue_id)
        except Issue.DoesNotExist:
            return {"error": f"Issue with ID {issue_id} not found in your organization"}
        return {
            "id": issue.id,
            "title": issue.title,
            "description": issue.description,
            "priority": issue.priority,
            "status": issue.status,
            "category": issue.category,
            "customer_name": issue.raised_by_customer.name if issue.raised_by_customer else None,
            "created_at": str(issue.created_at),
        }

    @tool(
        "List ALL available vendors/organizations in the system. Customers can create issues for any vendor. IMPORTANT: Call this BEFORE creating an issue to see all available vendors.",
        permission='issue:create',
    )
    def list_my_vendors_for_issues(self):
        vendors = [
            {
                "organization_id": vendor.organization_id,
                "organization_name": vendor.organization.name,
                "vendor_name": vendor.name,
                "display_name": f"{vendor.name} ({vendor.organization.name})",
                "vendor_email": vendor.email or "",
                "vendor_phone": vendor.phone or "",
                "contact_person": vendor.contact_person or "",
            }
            for vendor in Vendor.objects.filter(status='active').select_related('organization')
        ]
        if not vendors:
            vendors = [
                {
                    "organization_id": organization.id,
                    "organization_name": organization.name,
                    "vendor_name": organization.name,
                    "display_name": organization.name,
                    "vendor_email": "",
                    "vendor_phone": "",
                    "contact_person": "",
                }
                for organization in Organization.objects.all()
            ]
        if not vendors:
            return {"error": "No vendors found in the system. Please contact support."}
        return {
            "vendors": vendors,
            "count": len(vendors),
            "message": f"You can create issues for any of these {len(vendors)} vendor(s). Use the vendor_name or organization_name when creating an issue.",
        }

    @tool(
        "Create a new issue/support ticket for ANY vendor/organization. FOR CUSTOMERS: Specify vendor_name, organization_name, or organization_id (get list from list_my_vendors_for_issues).",
        permission='issue:create',
        title=string("Issue title (required)"),
        description=string("Issue description (required)"),
        priority=string("Priority: low, medium, high, urgent (default: medium)"),
        category=string("Category: quality, delivery, payment, communication, other (default: other)"),
        vendor_name=string("Vendor name (for customers - which vendor the issue is for)"),
        organization_name=string("Organization name (for customers - which organization the issue is for)"),
        organization_id=integer("Organization ID (for customers - alternative to vendor_name/organization_name)"),
        customer_id=integer("Associated customer ID (optional)"),
    )
    def create_issue(
        self,
        title: str,
        description: str,
        priority: str = "medium",
        category: str = "other",
        vendor_name: str = None,
        organization_name: str = None,
        organization_id: int = None,
        customer_id: int = None,
    ):
        # Customers choose the organization. For everyone else it's their own.
        if self.role == 'customer':
            target_org_id, error = self._chosen_organization(organization_id, organization_name, vendor_name)
            if error:
                return error
        elif self.org_id:
            target_org_id = self.org_id
        else:
            return {"error": NO_ORGANIZATION}

        try:
            raised_by = None
            if self.role == 'customer':
                raised_by = self._customer_of_user(target_org_id)
            elif customer_id:
                try:
                    raised_by = Customer.objects.get(id=customer_id, organization_id=target_org_id)
                except Customer.DoesNotExist:
                    return {"error": f"Customer with ID {customer_id} not found in the organization"}

            issue = Issue.objects.create(
                organization_id=target_org_id,
                title=title,
                description=description,
                priority=priority.lower() if priority else "medium",
                category=category.lower() if category else "other",
                raised_by_customer=raised_by,
                is_client_issue=self.role == 'customer' or bool(customer_id),
                created_by_id=self.user_context.get('user_id'),
                status="open",
            )
            linear_issue = publish_issue(issue, self.user_context.get('user_id'))

            try:
                vendor = Vendor.objects.get(organization_id=target_org_id).name
            except (Vendor.DoesNotExist, Vendor.MultipleObjectsReturned):
                vendor = "the vendor"

            response = {
                "success": True,
                "id": issue.id,
                "title": issue.title,
                "vendor": vendor,
                "message": f"Issue '{title}' created successfully for {vendor}. Issue ID: {issue.id}",
            }
            if linear_issue:
                response["linear_synced"] = True
                response["linear_url"] = linear_issue["url"]
                response["message"] += f" and synced to Linear: {linear_issue['url']}"
            return response
        except Exception as e:
            logger.error(f"Error creating issue: {e}", exc_info=True)
            return {"error": f"Failed to create issue: {e}"}

    @tool(
        "Update an existing issue's status, priority, title, or description. Organization ID is automatically determined from user context.",
        permission='issue:update',
        issue_id=integer("Issue ID (required)"),
        status=string("New status: open, in_progress, resolved, closed (optional)"),
        priority=string("New priority: low, medium, high, urgent (optional)"),
        title=string("New title (optional)"),
        description=string("New description (optional)"),
    )
    def update_issue(self, issue_id: int, status: str = None, priority: str = None, title: str = None, description: str = None):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}
        try:
            issue = self._issues().get(id=issue_id)
            old_status = issue.status
            if status:
                issue.status = status.lower()
            if priority:
                issue.priority = priority.lower()
            if title:
                issue.title = title
            if description:
                issue.description = description
            issue.save()
            changes = {'title': title, 'description': description, 'priority': priority}
            publish_changes(
                issue,
                self.user_context.get('user_id'),
                old_status,
                fields=[field for field, value in changes.items() if value],
            )
        except Issue.DoesNotExist:
            return {"error": f"Issue with ID {issue_id} not found in your organization"}
        except Exception as e:
            logger.error(f"Error updating issue: {e}", exc_info=True)
            return {"error": f"Failed to update issue: {e}"}
        return {
            "success": True,
            "id": issue.id,
            "title": issue.title,
            "status": issue.status,
            "priority": issue.priority,
            "message": f"Issue '{issue.title}' updated successfully",
        }

    @tool(
        "Mark an issue as resolved. Organization ID is automatically determined from user context.",
        permission='issue:update',
        issue_id=integer("Issue ID to resolve (required)"),
    )
    def resolve_issue(self, issue_id: int):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}
        try:
            issue = self._issues().get(id=issue_id)
            if issue.status != "resolved":
                resolve_issue(issue, self.user_context.get('user_id'))
        except Issue.DoesNotExist:
            return {"error": f"Issue with ID {issue_id} not found in your organization"}
        except Exception as e:
            logger.error(f"Error resolving issue: {e}", exc_info=True)
            return {"error": f"Failed to resolve issue: {e}"}
        return {
            "success": True,
            "id": issue.id,
            "title": issue.title,
            "status": issue.status,
            "message": f"Issue '{issue.title}' marked as resolved ✓",
        }

    @tool(
        "Permanently delete an issue. Only vendors and employees with delete permissions can delete issues. Customers cannot delete issues.",
        permission='issue:delete',
        issue_id=integer("Issue ID to delete (required)"),
    )
    def delete_issue(self, issue_id: int):
        if not self.org_id:
            return {"error": NO_ORGANIZATION}
        try:
            issue = self._issues().get(id=issue_id)
            title = issue.title
            issue.delete()
        except Issue.DoesNotExist:
            return {"error": f"Issue with ID {issue_id} not found in your organization"}
        except Exception as e:
            logger.error(f"Error deleting issue: {e}", exc_info=True)
            return {"error": f"Failed to delete issue: {e}"}
        return {
            "success": True,
            "id": issue_id,
            "title": title,
            "message": f"Issue '{title}' (ID: {issue_id}) has been permanently deleted ✓",
        }

    def _chosen_organization(self, organization_id, organization_name, vendor_name):
        """Return (organization id, None), or (None, error for Gemini) if the customer's choice is unclear."""
        if organization_id:
            if not Organization.objects.filter(id=organization_id).exists():
                return None, {"error": f"Organization with ID {organization_id} not found"}
            return organization_id, None

        if organization_name:
            found, error = _find_organization_id(Organization.objects.all(), organization_name, 'organization', 'id')
        elif vendor_name:
            found, error = _find_organization_id(Vendor.objects.filter(status='active'), vendor_name, 'vendor', 'organization_id')
        else:
            return None, {
                "error": "Please specify which vendor/organization to create the issue for.",
                "available_vendors": [vendor.name for vendor in Vendor.objects.filter(status='active')[:10]],
                "instruction": "Use vendor_name, organization_name, or use list_my_vendors_for_issues for full list.",
            }
        return found, {"error": error} if error else None

    def _customer_of_user(self, organization_id):
        """The user's customer record. The first time, creates one in the given organization."""
        try:
            user = User.objects.get(id=self.user_context.get('user_id'))
            return Customer.objects.filter(user=user).first() or Customer.objects.create(
                organization_id=organization_id,
                user=user,
                name=user.full_name,
                first_name=user.first_name,
                last_name=user.last_name,
                email=user.email,
                customer_type='individual',
                status='active',
            )
        except Exception as e:
            logger.error(f"Error creating/finding customer record: {e}", exc_info=True)
            return None
