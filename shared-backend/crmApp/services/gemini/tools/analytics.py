"""Statistics across the whole CRM."""

from django.db.models import Sum

from crmApp.models import Activity, Customer, Deal, Issue, Lead

from .base import ToolSet, tool


class AnalyticsTools(ToolSet):

    @tool(
        "Get comprehensive dashboard statistics for customers, leads, deals, and issues",
        permission='analytics:read',
    )
    def get_dashboard_stats(self):
        customers, leads, deals, issues, activities = (
            model.objects.filter(organization_id=self.org_id)
            for model in (Customer, Lead, Deal, Issue, Activity)
        )
        return {
            "customers": {
                "total": customers.count(),
                "active": customers.filter(status='active').count(),
            },
            "leads": {
                "total": leads.count(),
                "new": leads.filter(qualification_status='new').count(),
                "qualified": leads.filter(qualification_status='qualified').count(),
            },
            "deals": {
                "total": deals.count(),
                "total_value": float(deals.aggregate(total=Sum('value'))['total'] or 0),
                "won": deals.filter(is_won=True).count(),
            },
            "issues": {
                "total": issues.count(),
                "open": issues.filter(status='open').count(),
            },
            "activities": {
                "total": activities.count(),
                "completed": activities.filter(status='completed').count(),
                "pending": activities.filter(status__in=['scheduled', 'in_progress']).count(),
            },
        }
