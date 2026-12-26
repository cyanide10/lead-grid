"""Leads and the sales pipeline."""

import logging

from crmApp.models import Lead, Organization, Pipeline, PipelineStage
from crmApp.services import sales_pipeline

from .base import ToolSet, integer, string, tool

logger = logging.getLogger(__name__)


class PipelineToolSet(ToolSet):

    def _find_stage(self, stage):
        """
        Find a stage by its name or ID.

        Returns:
            (stage, None), or (None, error for Gemini) if there is no such stage.
        """
        stages = PipelineStage.objects.filter(pipeline__organization_id=self.org_id)
        by_id = stages.filter(id=stage) if str(stage).isdigit() else stages.none()
        found = by_id.first() or stages.filter(name__iexact=stage).first()
        if found:
            return found, None

        available_stages = list(stages.filter(is_active=True).values_list('name', flat=True))
        return None, {
            "error": f"Pipeline stage '{stage}' not found",
            "available_stages": available_stages,
            "hint": "Available stages: " + ", ".join(available_stages),
        }


class LeadTools(PipelineToolSet):

    def _leads(self):
        return Lead.objects.filter(organization_id=self.org_id)

    @tool(
        """List leads in the user's organization with their current pipeline stage.

IMPORTANT: Organization ID is automatically determined from user context.

Leads move through pipeline stages: Lead → Qualified → Proposal → Negotiation → Closed Won/Closed Lost

Each lead will show:
- Current pipeline stage (Lead, Qualified, Proposal, Negotiation, Closed Won, Closed Lost)
- Qualification status (new, contacted, qualified, etc.)
- Conversion status (is_converted = true when lead reaches Closed Won and becomes customer)

Use this function whenever the user asks about:
- "my leads", "show leads", "list leads"
- "leads in [stage name]"
- "what leads are in negotiation?"
- "show qualified leads"
""",
        permission='lead:read',
        status=string("Optional filter by qualification status: new, contacted, qualified, unqualified, converted, lost, or 'all' for all leads regardless of qualification status (default: all)"),
        limit=integer("Maximum number to return (default: 10, max: 100)"),
    )
    def list_leads(self, status: str = "all", limit: int = 10):
        if not self.org_id:
            return {"error": "No organization context found. Please ensure you're logged in."}

        leads = self._leads().filter(status='active')
        if status and status.lower() != "all":
            leads = leads.filter(qualification_status=status.lower())

        return [
            {
                "id": lead.id,
                "name": lead.name,
                "email": lead.email or "",
                "phone": lead.phone or "",
                "stage": lead.stage.name if lead.stage else "No stage",
                "qualification_status": lead.qualification_status,
                "status": lead.status,
                "source": lead.source,
                "is_converted": lead.is_converted,
            }
            for lead in leads.select_related('stage').order_by('-created_at')[:limit]
        ]

    @tool(
        "Create a new lead in the CRM",
        permission='lead:create',
        name=string("Lead name (required)"),
        email=string("Email address (required)"),
        phone=string("Phone number (optional)"),
        source=string("Lead source: website, referral, campaign, etc (default: website)"),
    )
    def create_lead(self, name: str, email: str, phone: str = "", source: str = "website"):
        if not self.org_id:
            return {"error": "No organization context found. Please ensure you're logged in."}
        lead = sales_pipeline.create_lead(
            Organization.objects.get(id=self.org_id),
            user=self.user_context['user_id'],
            name=name,
            email=email,
            phone=phone or "",
            source=source,
            status="active",
            qualification_status="new",
        )
        return {
            "success": True,
            "id": lead.id,
            "name": lead.name,
            "message": f"Lead '{name}' created successfully with ID {lead.id}",
        }

    @tool(
        "Update an existing lead's information",
        permission='lead:update',
        lead_id=integer("Lead ID (required)"),
        name=string("New name (optional)"),
        status=string("New qualification status: new, contacted, qualified, unqualified, lost (optional)"),
        score=integer("Lead score 0-100 (optional)"),
    )
    def update_lead(self, lead_id: int, name: str = None, status: str = None, score: int = None):
        try:
            lead = self._leads().get(id=lead_id)
        except Lead.DoesNotExist:
            return {"error": "Lead not found"}
        if status:
            status = {'disqualified': 'unqualified'}.get(status.lower(), status.lower())
            valid_statuses = [value for value, label in Lead.QUALIFICATION_STATUS_CHOICES]
            if status not in valid_statuses:
                return {"error": f"Invalid status '{status}'. Must be one of: {', '.join(valid_statuses)}"}
            lead.qualification_status = status
        if name:
            lead.name = name
        if score is not None:
            lead.lead_score = score
        lead.save()
        return {
            "success": True,
            "id": lead.id,
            "name": lead.name,
            "message": f"Lead '{lead.name}' updated successfully",
        }

    @tool(
        "Mark a lead as qualified (sets status to qualified and increases score)",
        permission='lead:update',
        lead_id=integer("Lead ID to qualify"),
    )
    def qualify_lead(self, lead_id: int):
        try:
            lead = self._leads().get(id=lead_id)
        except Lead.DoesNotExist:
            return {"error": "Lead not found"}
        lead.qualification_status = "qualified"
        lead.lead_score = max(lead.lead_score, 70)
        lead.save()
        return {
            "success": True,
            "id": lead.id,
            "name": lead.name,
            "message": f"Lead '{lead.name}' marked as qualified",
        }

    @tool(
        "Convert a qualified lead into a customer",
        permission='lead:update',
        lead_id=integer("Lead ID to convert"),
    )
    def convert_lead_to_customer(self, lead_id: int):
        try:
            lead = self._leads().get(id=lead_id)
            lead.qualification_status = "converted"
            customer = sales_pipeline.convert_lead_to_customer(
                lead,
                user=self.user_context['user_id'],
                history_notes='Automatically moved to Closed Won after conversion to customer via AI assistant',
            )
        except Lead.DoesNotExist:
            return {"error": "Lead not found"}
        except Exception as e:
            logger.error(f"Error converting lead to customer: {e}")
            return {"error": f"Failed to convert lead: {e}"}
        return {
            "success": True,
            "customer_id": customer.id,
            "customer_name": customer.name,
            "message": f"Lead '{lead.name}' converted to customer successfully."
                       + (f" Lead moved to '{lead.stage.name}' stage." if lead.stage and lead.stage.is_closed_won else ""),
        }

    @tool(
        "Get detailed information about a specific lead by ID",
        permission='lead:read',
        lead_id=integer("Lead ID to retrieve"),
    )
    def get_lead(self, lead_id: int):
        try:
            lead = self._leads().select_related('stage__pipeline', 'assigned_to').get(id=lead_id)
        except Lead.DoesNotExist:
            return {"error": f"Lead with ID {lead_id} not found"}

        stage = lead.stage
        pipeline = stage.pipeline if stage else None
        stage_info = "No stage assigned"
        if stage:
            stage_info = f"{pipeline.name} - {stage.name}" if pipeline else stage.name
            if stage.is_closed_won:
                stage_info += " (CLOSED WON - Lead is now a customer!)"
            elif stage.is_closed_lost:
                stage_info += " (CLOSED LOST - Deal not won)"

        return {
            "id": lead.id,
            "name": lead.name,
            "email": lead.email or "",
            "phone": lead.phone or "",
            "organization_name": lead.organization_name or "",
            "current_stage": stage.name if stage else "No stage",
            "stage_info": stage_info,
            "pipeline": pipeline.name if pipeline else "No pipeline",
            "qualification_status": lead.qualification_status,
            "status": lead.status,
            "source": lead.source,
            "is_converted": lead.is_converted,
            "converted_to_customer": "Yes - This lead has been converted to a customer" if lead.is_converted else "No - Still a lead",
            "lead_score": lead.lead_score,
            "estimated_value": float(lead.estimated_value) if lead.estimated_value else 0,
            "assigned_to": lead.assigned_to.full_name if lead.assigned_to else "Unassigned",
            "notes": lead.notes or "",
        }

    @tool(
        """Move a lead through the sales pipeline stages.

CRITICAL: ALWAYS allow the stage movement the user requests - there are NO restrictions!
- Users can move leads to ANY stage from ANY other stage
- Closed Lost leads CAN be moved back to active stages (reopening deals)
- Closed Won leads CAN be moved back if needed
- Users can jump forward or backward in the pipeline freely

The pipeline stages are in order:
1. Lead (initial stage)
2. Qualified (lead meets criteria)
3. Proposal (quote/proposal sent)
4. Negotiation (discussing terms)
5. Closed Won (deal won - lead automatically becomes a customer!)
6. Closed Lost (deal lost)

When you move a lead to 'Closed Won', the system will automatically:
- Convert the lead to a customer
- The customer will appear in the customers page
- Lead history is preserved

Use this function when user says things like:
- "Move lead to qualified"
- "Move closed lost lead back to qualified" (ALWAYS ALLOW THIS)
- "Reopen this lead" (move from Closed Lost to active stage)
- "Mark lead as proposal sent"
- "Lead won the deal" (use Closed Won)
- "Lead is in negotiation"
- "We lost this lead" (use Closed Lost)""",
        permission='lead:update',
        lead_id=integer("Lead ID to move"),
        stage=string("Stage name to move to. Valid stages: 'Lead', 'Qualified', 'Proposal', 'Negotiation', 'Closed Won', 'Closed Lost'"),
        notes=string("Optional notes about the stage change (e.g., reason for moving, deal details)"),
    )
    def move_lead_stage(self, lead_id: int, stage: str, notes: str = None):
        try:
            lead = self._leads().select_related('stage').get(id=lead_id)
        except Lead.DoesNotExist:
            return {"error": f"Lead with ID {lead_id} not found in your organization"}

        new_stage, error = self._find_stage(stage)
        if error:
            return error

        previous_stage = lead.stage
        sales_pipeline.move_lead(
            lead,
            new_stage,
            user=self.user_context['user_id'],
            notes=notes or "Moved by AI assistant",
        )

        from_stage = previous_stage.name if previous_stage else 'None'
        message = f"✅ Lead '{lead.name}' moved from '{from_stage}' to '{new_stage.name}'"
        if new_stage.is_closed_won:
            message += "\n\n🎉 DEAL WON! This lead will be automatically converted to a customer and will appear in the Customers page."
            message += "\n📊 The lead will remain visible in the sales pipeline history."
        elif new_stage.is_closed_lost:
            message += "\n\n❌ Deal marked as lost. The lead remains in the system for future follow-up."

        return {
            "success": True,
            "message": message,
            "from_stage": from_stage,
            "to_stage": new_stage.name,
            "pipeline": new_stage.pipeline.name,
            "is_closed_won": new_stage.is_closed_won,
            "is_closed_lost": new_stage.is_closed_lost,
            "lead_id": lead.id,
            "lead_name": lead.name,
        }

    @tool(
        "Get all available pipeline stages for leads in the organization. Shows the complete sales pipeline with stage order, names, and status. Use this to understand what stages exist before moving leads.",
        permission='lead:read',
    )
    def get_pipeline_stages(self):
        pipelines = Pipeline.objects.filter(organization_id=self.org_id, is_active=True)
        return {
            "success": True,
            "pipelines": [
                {
                    "pipeline_id": pipeline.id,
                    "pipeline_name": pipeline.name,
                    "stages": [
                        {
                            "id": stage.id,
                            "name": stage.name,
                            "order": stage.order,
                            "probability": float(stage.probability),
                            "is_closed_won": stage.is_closed_won,
                            "is_closed_lost": stage.is_closed_lost,
                        }
                        for stage in pipeline.stages.filter(is_active=True).order_by('order')
                    ],
                }
                for pipeline in pipelines
            ],
        }
