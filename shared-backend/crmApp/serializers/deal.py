"""
Deal, Pipeline, and PipelineStage serializers
"""

from datetime import date

from rest_framework import serializers

from crmApp.models import Deal, Employee, Pipeline, PipelineStage
from crmApp.services import sales_pipeline
from .customer import CustomerListSerializer
from .employee import EmployeeListSerializer
from .mixins import FullAnswerMixin, RelatedIdField, SameOrganizationMixin


class PipelineStageSerializer(serializers.ModelSerializer):
    """Serializer for pipeline stages"""
    
    class Meta:
        model = PipelineStage
        fields = [
            'id', 'pipeline', 'name', 'description', 'order',
            'probability', 'is_active', 'is_closed_won',
            'is_closed_lost', 'auto_move_after_days', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
    
    def validate_pipeline(self, pipeline):
        """Stages can't be added or moved to a pipeline of another organization"""
        organization = self.instance.pipeline.organization if self.instance else self.context['organization']
        if pipeline.organization != organization:
            raise serializers.ValidationError(f'Invalid pk "{pipeline.pk}" - object does not exist.')
        return pipeline


class PipelineSerializer(serializers.ModelSerializer):
    """Serializer for pipelines with stages"""
    stages = PipelineStageSerializer(many=True, read_only=True)
    stage_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Pipeline
        fields = [
            'id', 'organization', 'code', 'name', 'description',
            'is_active', 'is_default', 'created_at', 'updated_at',
            'stages', 'stage_count'
        ]
        read_only_fields = ['id', 'organization', 'code', 'created_at', 'updated_at']
    
    def get_stage_count(self, obj):
        return obj.stages.count()


class DealNamesSerializer(serializers.ModelSerializer):
    """What deals look like in all responses: names next to the IDs, and the stage as its key"""
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    assigned_to_name = serializers.SerializerMethodField()
    stage = serializers.SerializerMethodField()
    stage_name = serializers.CharField(source='stage.name', read_only=True)
    stage_id = serializers.IntegerField(source='stage.id', read_only=True)
    
    def get_assigned_to_name(self, obj):
        if obj.assigned_to:
            return obj.assigned_to.full_name
        return None
    
    def get_stage(self, obj):
        return sales_pipeline.get_stage_key(obj.stage)


class DealListSerializer(DealNamesSerializer):
    """Lightweight serializer for deal lists"""
    
    class Meta:
        model = Deal
        fields = [
            'id', 'code', 'title', 'customer', 'customer_name', 'value',
            'currency', 'stage', 'stage_id', 'stage_name', 'probability',
            'expected_close_date', 'assigned_to', 'assigned_to_name',
            'status', 'priority', 'is_won', 'is_lost', 'created_at', 'updated_at'
        ]


class DealSerializer(DealNamesSerializer):
    """Full deal serializer"""
    customer = CustomerListSerializer(read_only=True)
    pipeline = PipelineSerializer(read_only=True)
    stage_obj = PipelineStageSerializer(source='stage', read_only=True)
    assigned_to = EmployeeListSerializer(read_only=True)
    
    class Meta:
        model = Deal
        fields = [
            'id', 'organization', 'code', 'customer', 'customer_name', 'pipeline',
            'stage', 'stage_id', 'stage_name', 'stage_obj', 'title', 'description',
            'value', 'currency', 'probability', 'expected_revenue',
            'expected_close_date', 'actual_close_date', 'status', 'priority',
            'assigned_to', 'assigned_to_name', 'is_won', 'is_lost', 'lost_reason',
            'source', 'tags', 'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'code', 'expected_revenue', 'created_at', 'updated_at']


class DealCreateSerializer(SameOrganizationMixin, FullAnswerMixin, serializers.ModelSerializer):
    """
    Serializer for creating deals. The customer, lead, pipeline, stage and employee
    can also be given as customer_id, lead_id, etc.
    """
    answer_serializer = DealSerializer
    
    class Meta:
        model = Deal
        fields = [
            'customer', 'lead', 'pipeline', 'stage', 'title', 'description', 'value', 'currency',
            'probability', 'expected_close_date', 'priority', 'assigned_to', 'source', 'tags', 'notes'
        ]
    
    def to_internal_value(self, data):
        data = data.copy()
        for field in ('customer', 'lead', 'pipeline', 'stage', 'assigned_to'):
            if field not in data and f'{field}_id' in data:
                data[field] = data[f'{field}_id']
        return super().to_internal_value(data)
    
    def create(self, validated_data):
        return sales_pipeline.create_deal(**validated_data)
    
    def validate_value(self, value):
        """Validate deal value is positive"""
        if value is not None and value < 0:
            raise serializers.ValidationError(
                "Deal value cannot be negative."
            )
        return value
    
    def validate_probability(self, value):
        """Validate probability is between 0 and 100"""
        if value is not None:
            if value < 0 or value > 100:
                raise serializers.ValidationError(
                    "Probability must be between 0 and 100 percent."
                )
        return value
    
    def validate_title(self, value):
        """Validate title is not empty and has minimum length"""
        if not value or len(value.strip()) < 3:
            raise serializers.ValidationError(
                "Deal title must be at least 3 characters long."
            )
        return value
    
    def validate_expected_close_date(self, value):
        """Validate expected close date is not in the past"""
        if value and value < date.today():
            raise serializers.ValidationError(
                "Expected close date cannot be in the past."
            )
        return value
    
    def validate(self, attrs):
        # A deal from a lead gets its customer when it's won
        if not attrs.get('customer') and not attrs.get('lead'):
            raise serializers.ValidationError({
                'customer': "Either customer or lead is required for creating a deal."
            })
        return attrs


class DealUpdateSerializer(FullAnswerMixin, serializers.ModelSerializer):
    """Serializer for updating deals"""
    answer_serializer = DealSerializer
    
    stage_id = RelatedIdField(PipelineStage, required=False, allow_null=True)
    stage = RelatedIdField(PipelineStage, write_only=True, required=False, allow_null=True)
    assigned_to_id = RelatedIdField(Employee, required=False, allow_null=True)
    assigned_to = RelatedIdField(Employee, write_only=True, required=False, allow_null=True)
    
    class Meta:
        model = Deal
        fields = [
            'title', 'description', 'value', 'currency', 'probability',
            'expected_close_date', 'actual_close_date', 'status',
            'priority', 'stage', 'stage_id', 'assigned_to', 'assigned_to_id',
            'is_won', 'is_lost', 'lost_reason', 'source', 'tags', 'notes'
        ]
    
    def validate(self, attrs):
        # Handle backward compatibility for stage/stage_id
        if 'stage' in attrs:
            attrs['stage_id'] = attrs.pop('stage')
        if 'assigned_to' in attrs:
            attrs['assigned_to_id'] = attrs.pop('assigned_to')
        
        return attrs
