"""
What else happens when an issue is raised, changed, resolved or assigned: its copy
in Linear is updated, and the people involved are notified in real time.

Shared by the API, the AI assistant and the MCP tools.
"""

from django.utils import timezone

from crmApp.models import Employee
from crmApp.services.issue_linear_service import IssueLinearService
from crmApp.services.pusher_service import pusher_service


def publish_issue(issue, user_id, request=None):
    """
    Copy a new issue to Linear, and notify the people involved.

    Args:
        user_id: ID of the user who created the issue
        request: The request, if it can name the Linear team

    Returns:
        Linear's data for the issue, or None if it wasn't copied
    """
    linear_issue = IssueLinearService().copy_issue(issue, request)
    pusher_service.send_issue_created(issue, _people_involved(issue, user_id))
    return linear_issue


def publish_changes(issue, user_id, old_status, fields=(), description=None):
    """
    Update the copy of a changed issue in Linear, and notify the people involved.

    Args:
        user_id: ID of the user who changed the issue
        old_status: The status before the change
        fields, description: See IssueLinearService.push_changes

    Returns:
        bool: Whether the issue was updated in Linear
    """
    synced = IssueLinearService().push_changes(issue, fields, description)
    notify_changed(issue, user_id, old_status)
    return synced


def notify_changed(issue, user_id, old_status):
    """Notify the people involved that this user changed an issue."""
    pusher_service.send_issue_updated(issue, _people_involved(issue, user_id), old_status)


def resolve_issue(issue, user_id, notes=None):
    """
    Mark an issue as resolved. The notes are added to those from an earlier time.

    Returns:
        bool: Whether the issue was updated in Linear
    """
    old_status = issue.status
    description = issue.description
    issue.status = 'resolved'
    issue.resolved_at = timezone.now()
    issue.resolved_by = Employee.objects.filter(user=user_id, organization=issue.organization).first()
    if notes:
        issue.resolution_notes = f"{issue.resolution_notes}\n\n{notes}" if issue.resolution_notes else notes
        description = f"{description}\n\n--- Resolution Notes ---\n{notes}"
    issue.save()
    return publish_changes(issue, user_id, old_status, description=description)


def reopen_issue(issue, user_id):
    """
    Returns:
        bool: Whether the issue was updated in Linear
    """
    old_status = issue.status
    issue.status = 'open'
    issue.resolved_at = None
    issue.resolved_by = None
    issue.save()
    return publish_changes(issue, user_id, old_status)


def assign_issue(issue, employee, user_id):
    """Assign an issue to an employee, who then works on it if it was open."""
    old_status = issue.status
    issue.assigned_to = employee
    if issue.status == 'open':
        issue.status = 'in_progress'
    issue.save()
    publish_changes(issue, user_id, old_status)


def _people_involved(issue, user_id):
    """The IDs of this user, the customer who raised the issue, and the organization's employees."""
    customer = issue.raised_by_customer
    employees = Employee.objects.filter(organization=issue.organization_id, status='active', user__isnull=False)
    return [
        user_id,
        *([customer.user_id] if customer and customer.user_id else []),
        *employees.values_list('user_id', flat=True),
    ]
