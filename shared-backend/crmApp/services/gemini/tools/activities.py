"""Activities: calls, emails, meetings, notes and tasks."""

from typing import Optional

from crmApp.models import Activity
from crmApp.services.activity_feed import get_activity_feed

from .base import ToolSet, integer, string, tool

ACTIVITY_TYPES = ('call', 'email', 'telegram', 'meeting', 'note', 'task')
ACTIVITY_STATUSES = ('scheduled', 'in_progress', 'completed', 'cancelled')


class ActivityTools(ToolSet):

    @tool(
        "List activities (calls, emails, meetings, notes, tasks) in the organization. Activities track customer interactions and communications. Returns a list of activities - display ALL returned activities to the user, do not limit to just one.",
        permission='activity:read',
        activity_type=string("Filter by type: call, email, telegram, meeting, note, task"),
        status=string("Filter by status: scheduled, in_progress, completed, cancelled"),
        customer_id=integer("Filter by customer ID"),
        lead_id=integer("Filter by lead ID"),
        deal_id=integer("Filter by deal ID"),
        assigned_to=integer("Filter by assigned employee ID"),
        search=string("Search by title, description, or customer name"),
        limit=integer("Maximum number to return (default: 50 for better visibility, max: 100, min: 1). Set to 50-100 when user asks to see activities without a specific count."),
    )
    def list_activities(
        self,
        activity_type: Optional[str] = None,
        status: Optional[str] = None,
        customer_id: Optional[int] = None,
        lead_id: Optional[int] = None,
        deal_id: Optional[int] = None,
        assigned_to: Optional[int] = None,
        search: Optional[str] = None,
        limit: int = 50,
    ):
        if not self.org_id:
            return {"error": "No organization context found"}
        feed = get_activity_feed(
            self.org_id,
            activity_type=activity_type,
            status=status,
            customer_id=customer_id,
            lead_id=lead_id,
            deal_id=deal_id,
            assigned_to=assigned_to,
            search=search,
        )
        return feed[:min(max(limit, 1), 100)]

    @tool(
        "Get detailed information about a specific activity by ID",
        permission='activity:read',
        activity_id=integer("Activity ID (required)"),
    )
    def get_activity(self, activity_id: int):
        if not self.org_id:
            return {"error": "No organization context found"}
        try:
            activity = Activity.objects.select_related('customer', 'assigned_to').get(
                id=activity_id,
                organization_id=self.org_id,
            )
        except Activity.DoesNotExist:
            return {"error": f"Activity {activity_id} not found in your organization"}

        customer, assignee = activity.customer, activity.assigned_to
        return {
            "id": activity.id,
            "activity_type": activity.activity_type,
            "title": activity.title,
            "description": activity.description,
            "customer_id": activity.customer_id,
            "customer_name": activity.customer_name or (customer.name if customer else None),
            "lead_id": activity.lead_id,
            "deal_id": activity.deal_id,
            "assigned_to_id": activity.assigned_to_id,
            "assigned_to_name": assignee.full_name if assignee else None,
            "status": activity.status,
            "scheduled_at": str(activity.scheduled_at) if activity.scheduled_at else None,
            "completed_at": str(activity.completed_at) if activity.completed_at else None,
            "created_at": str(activity.created_at),
            "duration_minutes": activity.duration_minutes,
        }

    @tool(
        "Get activity statistics for the organization, including counts by type and status",
        permission='activity:read',
        activity_type=string("Filter by activity type (optional)"),
    )
    def get_activity_stats(self, activity_type: str = None):
        if not self.org_id:
            return {"error": "No organization context found"}

        activities = Activity.objects.filter(organization_id=self.org_id)
        if activity_type:
            activities = activities.filter(activity_type=activity_type)

        by_type = {name: activities.filter(activity_type=name).count() for name in ACTIVITY_TYPES}
        by_status = {name: activities.filter(status=name).count() for name in ACTIVITY_STATUSES}
        return {
            "total_activities": activities.count(),
            "completed": by_status['completed'],
            "pending": by_status['scheduled'] + by_status['in_progress'],
            "by_type": {name: count for name, count in by_type.items() if count},
            "by_status": {name: count for name, count in by_status.items() if count},
        }
