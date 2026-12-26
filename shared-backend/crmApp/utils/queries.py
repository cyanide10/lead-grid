"""Queries shared by the viewsets, serializers and tools."""

from django.db.models import Count, Q, Sum

from crmApp.models import Customer, CustomerOrganization, PipelineStage, User


def count_by(queryset, field, values=None):
    """
    Count, in one query, the objects that have each value in a field:
    the given values, or else all the choices of the field.
    """
    return _aggregate_by(queryset, field, values, Count('pk'))


def sum_by(queryset, field, summed_field):
    """Add up summed_field, in one query, for each of the choices of a field."""
    return _aggregate_by(queryset, field, None, Sum(summed_field))


def _aggregate_by(queryset, field, values, aggregate):
    results = dict(queryset.order_by().values_list(field).annotate(aggregate))
    if values is None:
        values = [value for value, label in queryset.model._meta.get_field(field).choices]
    return {value: results.get(value) or 0 for value in values}


def customers_in(organization_ids):
    """
    A filter for the customers of these organizations: those who have one of them as
    their primary organization, or are linked to one of them.
    """
    links = CustomerOrganization.objects.filter(organization_id__in=organization_ids)
    return Q(organization_id__in=organization_ids) | Q(id__in=links.values('customer_id'))


def in_organization(queryset, organization):
    """
    Only the records of an organization. Users belong to it if they are a member,
    customers also if they are linked to it.
    """
    if queryset.model is User:
        return queryset.filter(
            user_organizations__organization=organization,
            user_organizations__is_active=True
        )
    if queryset.model is Customer:
        return queryset.filter(customers_in([organization]))
    if queryset.model is PipelineStage:
        return queryset.filter(pipeline__organization=organization)
    return queryset.filter(organization=organization)


def find_by_id(queryset, object_id, field='pk'):
    """Get an object by an ID from a request: None if there is none, or if it isn't a valid ID."""
    try:
        return queryset.get(**{field: object_id})
    except (queryset.model.DoesNotExist, ValueError, TypeError):
        return None
