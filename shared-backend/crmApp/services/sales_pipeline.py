"""
The sales pipeline: its stages, and what it means for customers and deals
when a lead or deal moves through them.

Shared by the API, the AI assistant and the MCP tools.
"""

from django.db import transaction
from django.utils import timezone

from crmApp.models import Customer, Deal, Employee, Lead, LeadStageHistory, Pipeline, PipelineStage

# The stages of a new pipeline, by the key that the web and Android apps use
DEFAULT_STAGES = {
    'lead': {'name': 'Lead', 'order': 1, 'probability': 10, 'description': 'Initial contact and research'},
    'qualified': {'name': 'Qualified', 'order': 2, 'probability': 25, 'description': 'Qualifying the opportunity'},
    'proposal': {'name': 'Proposal', 'order': 3, 'probability': 50, 'description': 'Proposal submitted'},
    'negotiation': {'name': 'Negotiation', 'order': 4, 'probability': 75, 'description': 'Contract negotiation'},
    'closed-won': {'name': 'Closed Won', 'order': 5, 'probability': 100, 'is_closed_won': True, 'description': 'Deal won'},
    'closed-lost': {'name': 'Closed Lost', 'order': 6, 'probability': 0, 'is_closed_lost': True, 'description': 'Deal lost'},
}


# Stages

def get_default_pipeline(organization):
    return Pipeline.objects.filter(
        organization=organization,
        is_active=True
    ).order_by('-is_default', '-created_at').first()


@transaction.atomic
def create_default_pipeline(organization):
    pipeline = Pipeline.objects.create(
        organization=organization,
        name='Sales Pipeline',
        code='SALES',
        is_active=True,
        is_default=True
    )
    for stage in DEFAULT_STAGES.values():
        PipelineStage.objects.create(pipeline=pipeline, **stage)
    return pipeline


def get_first_stage(organization, pipeline=None):
    """
    Get the stage where new leads and deals start, by default in the default pipeline.
    None if the organization has no pipeline.
    """
    pipeline = pipeline or get_default_pipeline(organization)
    if not pipeline:
        return None
    stages = pipeline.stages.order_by('order')
    return stages.filter(name__icontains='lead').first() or stages.first()


def get_stage(organization, stage_id=None, key=None, name=None):
    """
    Get the stage with this ID, or else the one with this key or name in the default pipeline.
    Creates the default pipeline, or one of its default stages, if it's missing.
    
    Returns:
        PipelineStage instance or None
    """
    if stage_id:
        stage = PipelineStage.objects.filter(id=stage_id, pipeline__organization=organization).first()
        if stage:
            return stage
    
    pipeline = get_default_pipeline(organization) or create_default_pipeline(organization)
    default = DEFAULT_STAGES.get((key or '').lower().replace('_', '-'))
    if default:
        name = default['name']
    if not name:
        return None
    
    stages = pipeline.stages.order_by('order')
    stage = stages.filter(name__iexact=name).first() or stages.filter(name__icontains=name).first()
    if not stage and default:
        stage = PipelineStage.objects.create(pipeline=pipeline, **default)
    return stage


def get_stage_key(stage):
    """Get the key of a stage in DEFAULT_STAGES. Stages with other names count as 'lead'."""
    key = stage.name.lower().replace(' ', '-') if stage else 'lead'
    key = {'won': 'closed-won', 'lost': 'closed-lost'}.get(key, key)
    return key if key in DEFAULT_STAGES else 'lead'


# Leads

@transaction.atomic
def create_lead(organization, user=None, **fields):
    """
    Create a lead in the first stage of the pipeline.
    
    Args:
        user: Who creates it, for the lead's history: User instance or ID (optional)
    """
    lead = Lead.objects.create(organization=organization, stage=get_first_stage(organization), **fields)
    if lead.stage:
        _add_to_history(lead, None, user, 'Lead created with initial stage')
    return lead


def set_lead_stage(lead, stage, user=None, notes=None):
    """
    Put a lead in a stage and record the change in its history. Doesn't save the lead.
    To move it through the pipeline, with all that comes with winning, use move_lead.
    """
    previous_stage = lead.stage
    lead.stage = stage
    if stage != previous_stage:
        _add_to_history(lead, previous_stage, user, notes)


def _add_to_history(lead, previous_stage, user, notes):
    LeadStageHistory.objects.create(
        lead=lead,
        organization=lead.organization,
        stage=lead.stage,
        previous_stage=previous_stage,
        changed_by=_get_employee(user, lead.organization),
        notes=notes
    )


def _get_employee(user, organization):
    return Employee.objects.filter(user=user, organization=organization).first() if user else None


@transaction.atomic
def move_lead(lead, stage, user=None, notes=None):
    """
    Move a lead to a stage. In a won stage, the lead becomes an active customer with
    a won deal. Moving it out again reopens the deal and deactivates the customer,
    unless they have other won deals.
    """
    if stage.is_closed_won:
        lead.is_converted = True
        lead.converted_at = lead.converted_at or timezone.now()
        customer = _get_or_create_customer(lead.organization, **_customer_fields(lead))
        deal = Deal.objects.filter(lead=lead, stage=stage, is_won=True).first() or _new_deal(lead, stage)
        deal.customer = customer
        close_deal(deal, won=True)
    elif lead.stage and lead.stage.is_closed_won:
        customer = Customer.objects.filter(
            organization=lead.organization,
            converted_from_lead=lead
        ).first()
        for deal in Deal.objects.filter(lead=lead, organization=lead.organization, is_won=True):
            reopen_deal(deal)
            deal.save()
        if customer:
            _deactivate_without_won_deals(customer, lead.organization)
    
    set_lead_stage(lead, stage, user, notes)
    lead.save()


@transaction.atomic
def convert_lead_to_customer(lead, user=None, history_notes=None, **customer_fields):
    """
    Make a lead a new customer, without a deal, and move it to the won stage.
    
    Args:
        user: Who converts it: User instance or ID (optional)
        history_notes: For the lead's stage history (optional)
        customer_fields: Fields of the customer that don't come from the lead
    """
    customer = Customer.objects.create(
        organization=lead.organization,
        **{**_customer_fields(lead), **customer_fields}
    )
    
    won_stage = PipelineStage.objects.filter(
        pipeline__organization=lead.organization,
        is_closed_won=True,
        is_active=True
    ).first()
    if won_stage:
        set_lead_stage(lead, won_stage, user, history_notes)
    
    lead.is_converted = True
    lead.converted_at = timezone.now()
    lead.converted_by = _get_employee(user, lead.organization)
    lead.save()
    return customer


@transaction.atomic
def convert_lead_to_deal(lead, stage):
    """Create a deal from a lead. The lead only becomes a customer if the stage is a won one."""
    deal = _new_deal(lead, stage)
    if stage.is_closed_won:
        deal.customer = _get_or_create_customer(lead.organization, **_customer_fields(lead))
        close_deal(deal, won=True)
    else:
        deal.save()
    
    lead.is_converted = True
    lead.converted_at = timezone.now()
    if lead.assigned_to:
        lead.converted_by = lead.assigned_to
    lead.save()
    return deal


# Deals

@transaction.atomic
def create_deal(organization, pipeline=None, stage=None, **fields):
    """
    Create a deal in a stage, by default the first one of the pipeline.
    In a won stage, the deal is won right away (see move_deal).
    """
    stage = stage or get_first_stage(organization, pipeline)
    if not stage:
        return Deal.objects.create(organization=organization, pipeline=pipeline, **fields)
    
    fields.setdefault('probability', stage.probability)
    deal = Deal(organization=organization, pipeline=stage.pipeline, stage=stage, **fields)
    if stage.is_closed_won:
        move_deal(deal, stage)
    elif stage.is_closed_lost:
        close_deal(deal, won=False)
    else:
        deal.save()
    return deal


@transaction.atomic
def move_deal(deal, stage):
    """
    Move a deal to a stage. A won deal gets an active customer: its own, its lead's or a new one.
    When it's no longer won, the customer is deactivated, unless they have other won deals.
    """
    was_won = deal.is_won
    deal.stage = stage
    deal.probability = stage.probability
    
    if stage.is_closed_won:
        if deal.customer:
            _activate(deal.customer)
        elif deal.lead:
            deal.customer = _get_or_create_customer(deal.organization, **_customer_fields(deal.lead))
        else:
            deal.customer = _get_or_create_customer(
                deal.organization,
                name=deal.title,
                source=deal.source or 'deal'
            )
        close_deal(deal, won=True)
        return
    
    if was_won:
        reopen_deal(deal)
    deal.save()
    if was_won and deal.customer:
        _deactivate_without_won_deals(deal.customer, deal.organization)


def close_deal(deal, won, lost_reason=None):
    """Mark a deal as won or lost, and save it."""
    deal.is_won = won
    deal.is_lost = not won
    if not won:
        deal.lost_reason = lost_reason or ''
    deal.actual_close_date = timezone.now().date()
    deal.status = 'closed'
    deal.save()


def reopen_deal(deal):
    """Make a won or lost deal active again. Doesn't save it."""
    deal.is_won = False
    deal.is_lost = False
    deal.actual_close_date = None
    deal.status = 'open'


def _new_deal(lead, stage):
    return Deal(
        organization=lead.organization,
        lead=lead,
        pipeline=stage.pipeline,
        stage=stage,
        title=lead.name or lead.organization_name or 'Deal',
        description=lead.notes or '',
        value=lead.estimated_value if lead.estimated_value is not None else 0,
        probability=stage.probability,
        assigned_to=lead.assigned_to,
        source=lead.source,
        tags=lead.tags or [],
        notes=f"Converted from lead: {lead.code}\n{lead.notes or ''}"
    )


# Customers

def _customer_fields(lead):
    """The fields of the customer that a lead becomes."""
    first_name, last_name = (*(lead.name or '').split(maxsplit=1), '', '')[:2]
    return {
        'name': lead.name or lead.organization_name or 'Customer',
        'first_name': first_name or lead.organization_name or '',
        'last_name': last_name,
        'company_name': lead.organization_name,
        'customer_type': 'business' if lead.organization_name else 'individual',
        'email': lead.email,
        'phone': lead.phone,
        'status': 'active',
        'source': lead.source or 'lead',
        'address': lead.address,
        'city': lead.city,
        'state': lead.state,
        'postal_code': lead.postal_code,
        'country': lead.country,
        'notes': lead.notes,
        'converted_from_lead': lead,
        'converted_at': timezone.now(),
    }


def _get_or_create_customer(organization, *, name, email=None, **fields):
    """
    Get the customer with this email address (or, without one, this name) and activate them,
    or create them with the given fields.
    """
    customers = Customer.objects.filter(organization=organization)
    customer = (customers.filter(email=email) if email else customers.filter(name=name)).first()
    if not customer:
        # Customers need an email address (see docs/known-issues.md)
        email = email or f"{name.lower().replace(' ', '.')}@example.com"
        return Customer.objects.create(organization=organization, name=name, email=email, **fields)
    
    for field in ('converted_from_lead', 'converted_at'):
        if not getattr(customer, field):
            setattr(customer, field, fields.get(field))
    _activate(customer, 'converted_from_lead', 'converted_at')
    return customer


def _activate(customer, *changed_fields):
    customer.status = 'active'
    customer.save(update_fields=['status', *changed_fields])


def _deactivate_without_won_deals(customer, organization):
    if not Deal.objects.filter(customer=customer, organization=organization, is_won=True).exists():
        customer.status = 'inactive'
        customer.save(update_fields=['status'])
