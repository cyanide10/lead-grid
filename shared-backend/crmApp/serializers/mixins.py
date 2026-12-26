"""
Mixins and fields shared by the serializers.
"""

from rest_framework import serializers

from crmApp.models import Organization
from crmApp.utils.queries import find_by_id, in_organization


def _get_organization(serializer):
    """
    The organization of the record that a serializer writes. When creating
    a record, the view has to pass its 'organization' in the context.
    """
    return serializer.instance.organization if serializer.instance else serializer.context['organization']


class SameOrganizationMixin:
    """
    For serializers that write a record of an organization: it can only refer to others
    of the same organization. Goes before ModelSerializer in the list of base classes.
    """
    
    def get_fields(self):
        fields = super().get_fields()
        organization = _get_organization(self)
        for field in fields.values():
            if (
                isinstance(field, serializers.PrimaryKeyRelatedField)
                and not field.read_only
                and field.queryset.model is not Organization
            ):
                field.queryset = in_organization(field.queryset, organization)
        return fields


class RelatedIdField(serializers.IntegerField):
    """
    The ID of a record of the same organization, for fields such as assigned_to_id:
    
        assigned_to_id = RelatedIdField(Employee, required=False, allow_null=True)
    """
    
    def __init__(self, model, **kwargs):
        self.model = model
        super().__init__(**kwargs)
    
    def to_internal_value(self, data):
        object_id = super().to_internal_value(data)
        if not find_by_id(in_organization(self.model.objects, _get_organization(self.parent)), object_id):
            raise serializers.ValidationError(f'Invalid pk "{object_id}" - object does not exist.', code='does_not_exist')
        return object_id


class FullAnswerMixin:
    """
    For serializers that write a record: the API answers with the whole record, in the format
    of answer_serializer, not only with the fields that can be written. Goes before
    ModelSerializer in the list of base classes.
    """
    answer_serializer = None
    
    def to_representation(self, instance):
        return self.answer_serializer(instance, context=self.context).data
