"""
Audit log

Writes an entry whenever a record of one of the AUDITED_MODELS is created, changed
or deleted. Bulk operations (queryset.update, bulk_create) aren't logged.
"""

import logging

from django.db.models.signals import post_save, pre_delete, pre_save

from crmApp.middleware import get_current_user
from crmApp.models import (
    AuditLog, Customer, Deal, Employee, Issue, Lead, Order, Organization, Payment, Pipeline
)
from crmApp.utils.profile_context import get_user_active_profile

logger = logging.getLogger(__name__)

AUDITED_MODELS = (Customer, Lead, Deal, Employee, Issue, Order, Payment, Pipeline)
UNTRACKED_FIELDS = ('id', 'created_at', 'updated_at', 'code')

ACTION_VERBS = {'create': 'Created', 'update': 'Updated', 'delete': 'Deleted'}


def remember_original(sender, instance, **kwargs):
    """Keep the saved record, to see what changed once the new one is saved."""
    instance._audit_original = sender.objects.filter(pk=instance.pk).first() if instance.pk else None


def log_save(sender, instance, created, **kwargs):
    original = instance.__dict__.pop('_audit_original', None)
    if created:
        log_audit('create', instance)
        return
    if not original:
        return
    
    changes = get_changed_fields(original, instance)
    if changes:
        log_audit('update', instance, changes=changes)
    
    if sender is Deal and original.stage and instance.stage and original.stage_id != instance.stage_id:
        old_stage, new_stage = original.stage.name, instance.stage.name
        log_audit(
            'moved',
            instance,
            description=f"Moved deal '{instance.title}' from '{old_stage}' to '{new_stage}'",
            changes={'stage': {'old': old_stage, 'new': new_stage}}
        )
    if sender is Lead and instance.is_converted and not original.is_converted:
        log_audit('converted', instance, description=f"Converted lead '{instance.name}' to customer/deal")


def log_delete(sender, instance, origin=None, **kwargs):
    """
    Args:
        origin: What is being deleted: this record, or one (or a queryset) that it is deleted with
    """
    if getattr(origin, 'model', type(origin)) is Organization:
        return  # Its audit log is deleted too
    
    changes = {'deleted_id': instance.id, 'deleted_name': get_resource_name(instance)}
    for field in ('customer_id', 'lead_id', 'deal_id'):
        if getattr(instance, field, None):
            changes[field] = getattr(instance, field)
    log_audit('delete', instance, changes=changes, origin=origin)


for model in AUDITED_MODELS:
    pre_save.connect(remember_original, sender=model)
    post_save.connect(log_save, sender=model)
    # Not post_delete: by then the record has no ID and its relations are gone
    pre_delete.connect(log_delete, sender=model)


def log_audit(action, instance, changes=None, description=None, origin=None):
    """
    Write an entry about what someone did with a record of an organization. The user is
    the current one, or if that is unknown, the one who created the record.
    
    An error in here is logged, but doesn't stop the change itself.
    """
    try:
        organization = getattr(instance, 'organization', None)
        user = get_current_user() or getattr(instance, 'created_by', None)
        profile = get_user_active_profile(user)
        if not organization or not profile:
            return
        
        resource_type = type(instance).__name__.lower()
        resource_name = get_resource_name(instance)
        AuditLog.objects.create(
            organization=organization,
            # Someone who deletes their own account can't be referred to any more
            user=None if origin == user else user,
            user_email=user.email,
            user_profile_type=profile.profile_type,
            action=action,
            resource_type=resource_type,
            resource_id=instance.id,
            resource_name=resource_name,
            description=description or f"{ACTION_VERBS[action]} {resource_type}: {resource_name}",
            changes=changes or {},
            # Entries can't refer to a record that is being deleted
            **(get_related_entities(instance) if action != 'delete' else {})
        )
    except Exception as e:
        logger.error(f"Failed to create audit log: {e}", exc_info=True)


def get_changed_fields(original, instance):
    """Compare two versions of a record. Returns {'field': {'old': value, 'new': value}}."""
    changes = {}
    for field in instance._meta.fields:
        old, new = getattr(original, field.attname), getattr(instance, field.attname)
        if field.name not in UNTRACKED_FIELDS and old != new:
            changes[field.name] = {
                'old': str(old) if old is not None else None,
                'new': str(new) if new is not None else None
            }
    return changes


def get_resource_name(instance):
    """Get a human-readable name for the resource."""
    for field in ('name', 'title', 'email', 'code'):
        if hasattr(instance, field):
            return getattr(instance, field)
    return f"{type(instance).__name__} #{instance.id}"


def get_related_entities(instance):
    """Get the customer, lead and deal that a record is or belongs to."""
    return {
        'related_customer': instance if isinstance(instance, Customer) else getattr(instance, 'customer', None),
        'related_lead': instance if isinstance(instance, Lead) else getattr(instance, 'lead', None),
        'related_deal': instance if isinstance(instance, Deal) else getattr(instance, 'deal', None)
    }
