"""Deals."""

from django.db.models import Sum

from crmApp.models import Customer, Deal, Organization
from crmApp.services import sales_pipeline
from crmApp.utils.queries import customers_in

from .base import integer, number, string, tool
from .leads import PipelineToolSet

STAGES = "Lead, Qualified, Proposal, Negotiation, Closed Won, Closed Lost"


class DealTools(PipelineToolSet):

    def _deals(self):
        return Deal.objects.filter(organization_id=self.org_id)

    @tool(
        "List deals in the organization",
        permission='deal:read',
        stage=string(f"Filter by stage: {STAGES} (optional)"),
        limit=integer("Maximum number to return (default: 10)"),
    )
    def list_deals(self, stage: str = None, limit: int = 10):
        deals = self._deals().select_related('stage', 'customer').order_by('-created_at')
        if stage:
            found, error = self._find_stage(stage)
            if error:
                return error
            deals = deals.filter(stage=found)
        return [
            {
                "id": deal.id,
                "title": deal.title,
                "value": float(deal.value or 0),
                "stage": deal.stage.name if deal.stage else "No stage",
                "status": deal.status,
                "is_won": deal.is_won,
                "is_lost": deal.is_lost,
                "customer_name": deal.customer.name if deal.customer else None,
            }
            for deal in deals[:limit]
        ]

    @tool(
        "Create a new deal in the CRM",
        permission='deal:create',
        title=string("Deal title (required)"),
        value=number("Deal value in dollars (required)"),
        customer_id=integer("Associated customer ID (optional)"),
        stage=string(f"Deal stage: {STAGES} (default: Lead)"),
    )
    def create_deal(self, title: str, value: float, customer_id: int = None, stage: str = None):
        customer = None
        if customer_id:
            customer = Customer.objects.filter(customers_in([self.org_id]), id=customer_id).first()
            if not customer:
                return {"error": f"Customer with ID {customer_id} not found in the organization"}

        found, error = self._find_stage(stage) if stage else (None, None)
        if error:
            return error

        deal = sales_pipeline.create_deal(
            Organization.objects.get(id=self.org_id),
            stage=found,
            title=title,
            value=value,
            customer=customer,
        )
        return {
            "success": True,
            "id": deal.id,
            "title": deal.title,
            "value": float(deal.value),
            "message": f"Deal '{title}' created successfully",
        }

    @tool(
        "Update an existing deal's information",
        permission='deal:update',
        deal_id=integer("Deal ID (required)"),
        title=string("New title (optional)"),
        value=number("New value (optional)"),
        stage=string(f"New stage: {STAGES} (optional)"),
        status=string("New status: open, won, lost (optional)"),
    )
    def update_deal(self, deal_id: int, title: str = None, value: float = None, stage: str = None, status: str = None):
        if status and status.lower() not in ('open', 'won', 'lost'):
            return {"error": f"Unknown status '{status}'. Use open, won or lost."}

        new_stage, error = self._find_stage(stage) if stage else (None, None)
        if error:
            return error

        try:
            deal = self._deals().get(id=deal_id)
        except Deal.DoesNotExist:
            return {"error": "Deal not found"}
        if title:
            deal.title = title
        if value is not None:
            deal.value = value
        if new_stage:
            sales_pipeline.move_deal(deal, new_stage)
        if status and status.lower() == 'open':
            sales_pipeline.reopen_deal(deal)
        elif status:
            sales_pipeline.close_deal(deal, won=status.lower() == 'won')
        deal.save()
        return {
            "success": True,
            "id": deal.id,
            "title": deal.title,
            "message": f"Deal '{deal.title}' updated successfully",
        }

    @tool(
        "Mark a deal as won and close it",
        permission='deal:update',
        deal_id=integer("Deal ID to mark as won"),
    )
    def mark_deal_won(self, deal_id: int):
        try:
            deal = self._deals().get(id=deal_id)
        except Deal.DoesNotExist:
            return {"error": "Deal not found"}
        sales_pipeline.close_deal(deal, won=True)
        return {
            "success": True,
            "id": deal.id,
            "title": deal.title,
            "value": float(deal.value or 0),
            "message": f"Deal '{deal.title}' marked as won! 🎉",
        }

    @tool(
        "Mark a deal as lost and close it",
        permission='deal:update',
        deal_id=integer("Deal ID to mark as lost"),
        reason=string("Reason for losing the deal (optional)"),
    )
    def mark_deal_lost(self, deal_id: int, reason: str = ""):
        try:
            deal = self._deals().get(id=deal_id)
        except Deal.DoesNotExist:
            return {"error": "Deal not found"}
        sales_pipeline.close_deal(deal, won=False, lost_reason=reason)
        return {
            "success": True,
            "id": deal.id,
            "title": deal.title,
            "message": f"Deal '{deal.title}' marked as lost",
        }

    @tool("Get deal statistics including total value, won/lost counts", permission='deal:read')
    def get_deal_stats(self):
        deals = self._deals()
        return {
            "total_deals": deals.count(),
            "total_value": float(deals.aggregate(total=Sum('value'))['total'] or 0),
            "won_deals": deals.filter(is_won=True).count(),
            "lost_deals": deals.filter(is_lost=True).count(),
            "active_deals": deals.filter(is_won=False, is_lost=False).count(),
        }
