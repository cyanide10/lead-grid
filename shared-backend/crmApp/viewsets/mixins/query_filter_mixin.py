"""
Mixin for common queryset filtering patterns.
"""

from django.db.models import Q
from rest_framework.exceptions import ValidationError


class QueryFilterMixin:
    """
    Mixin for filtering a queryset by the query parameters of the request.
    """
    
    def apply_filters(self, queryset, lookups):
        """
        Filter by the parameters that are given. An ID that isn't a number gets an error.
        
        Args:
            queryset: Base queryset
            lookups: The field to filter on for each parameter, e.g. {'customer_id': 'related_customer_id'}
        """
        for parameter, lookup in lookups.items():
            value = self.request.query_params.get(parameter)
            if value:
                try:
                    queryset = queryset.filter(**{lookup: value})
                except ValueError as e:
                    raise ValidationError({parameter: ['Invalid value.']}) from e
        return queryset
    
    def apply_status_filter(self, queryset, request, field_name='status'):
        """Filter by the parameter and field with this name."""
        return self.apply_filters(queryset, {field_name: field_name})
    
    def apply_assigned_to_filter(self, queryset, request, field_name='assigned_to'):
        """Filter by the ID of an employee."""
        return self.apply_filters(queryset, {field_name: f'{field_name}_id'})
    
    def apply_search_filter(self, queryset, request, search_fields):
        """Filter by ?search=, a text that at least one of these fields has to contain."""
        search = request.query_params.get('search')
        if not search:
            return queryset
        query = Q()
        for field in search_fields:
            query |= Q(**{f'{field}__icontains': search})
        return queryset.filter(query)
    
    def apply_boolean_filter(self, queryset, request, field_name):
        """Filter by the parameter with this name. Everything but 'true' means false."""
        value = request.query_params.get(field_name)
        if value is not None:
            queryset = queryset.filter(**{field_name: value.lower() == 'true'})
        return queryset
