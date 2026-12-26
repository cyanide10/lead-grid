"""
Lead related serializers
"""

import logging

from rest_framework import serializers

from crmApp.models import Employee, Lead, LeadStageHistory, PipelineStage
from crmApp.services import sales_pipeline
from .employee import EmployeeListSerializer
from .mixins import FullAnswerMixin, RelatedIdField

logger = logging.getLogger(__name__)


class LeadListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for lead lists"""
    assigned_to_name = serializers.SerializerMethodField()
    stage_id = serializers.IntegerField(source='stage.id', read_only=True, allow_null=True)
    stage_name = serializers.CharField(source='stage.name', read_only=True, allow_null=True)
    pipeline_name = serializers.SerializerMethodField()
    stage_info = serializers.SerializerMethodField()
    
    class Meta:
        model = Lead
        fields = [
            'id', 'code', 'name', 'email', 'phone', 'organization_name',
            'job_title', 'status', 'source', 'qualification_status',
            'lead_score', 'estimated_value', 'assigned_to_name',
            'is_converted', 'stage_id', 'stage_name', 'pipeline_name', 
            'stage_info', 'created_at'
        ]
    
    def get_assigned_to_name(self, obj):
        if obj.assigned_to:
            return obj.assigned_to.full_name
        return None
    
    def get_pipeline_name(self, obj):
        if obj.stage and obj.stage.pipeline:
            return obj.stage.pipeline.name
        return None
    
    def get_stage_info(self, obj):
        """Provide comprehensive stage information"""
        if obj.stage:
            stage = obj.stage
            return f"{stage.pipeline.name} - {stage.name}"
        return "No stage assigned"


class LeadStageHistorySerializer(serializers.ModelSerializer):
    """Serializer for lead stage history"""
    stage_name = serializers.CharField(source='stage.name', read_only=True)
    previous_stage_name = serializers.CharField(source='previous_stage.name', read_only=True)
    changed_by_name = serializers.SerializerMethodField()
    
    class Meta:
        model = LeadStageHistory
        fields = [
            'id', 'stage', 'stage_name', 'previous_stage', 'previous_stage_name',
            'changed_by', 'changed_by_name', 'notes', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
    
    def get_changed_by_name(self, obj):
        if obj.changed_by:
            return obj.changed_by.full_name
        return None


class LeadSerializer(serializers.ModelSerializer):
    """Full lead serializer"""
    assigned_to = EmployeeListSerializer(read_only=True)
    converted_by_name = serializers.SerializerMethodField()
    stage_id = serializers.IntegerField(source='stage.id', read_only=True, allow_null=True)
    stage_name = serializers.CharField(source='stage.name', read_only=True, allow_null=True)
    pipeline_name = serializers.SerializerMethodField()
    stage_info = serializers.SerializerMethodField()
    stage_history = serializers.SerializerMethodField()
    
    class Meta:
        model = Lead
        fields = [
            'id', 'organization', 'code', 'name', 'organization_name',
            'job_title', 'email', 'phone', 'status', 'source',
            'qualification_status', 'assigned_to', 'lead_score',
            'estimated_value', 'is_converted', 'converted_at',
            'converted_by', 'converted_by_name', 'tags', 'notes',
            'campaign', 'referrer', 'address', 'city', 'state',
            'postal_code', 'country', 'stage', 'stage_id', 'stage_name',
            'pipeline_name', 'stage_info', 'stage_history', 
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'code', 'created_at', 'updated_at', 'converted_at', 'stage']
    
    def get_converted_by_name(self, obj):
        if obj.converted_by:
            return obj.converted_by.full_name
        return None
    
    def get_pipeline_name(self, obj):
        if obj.stage and obj.stage.pipeline:
            return obj.stage.pipeline.name
        return None
    
    def get_stage_info(self, obj):
        """Provide comprehensive stage information for AI to understand"""
        if obj.stage:
            stage = obj.stage
            pipeline = stage.pipeline
            info = f"{pipeline.name} - {stage.name}"
            if stage.is_closed_won:
                info += " (Closed Won)"
            elif stage.is_closed_lost:
                info += " (Closed Lost)"
            return info
        return "No stage assigned - lead not yet in sales pipeline"
    
    def get_stage_history(self, obj):
        """Get stage history for the lead"""
        history = LeadStageHistory.objects.filter(lead=obj).order_by('-created_at')[:20]  # Last 20 entries
        return LeadStageHistorySerializer(history, many=True).data


class LeadCreateSerializer(FullAnswerMixin, serializers.ModelSerializer):
    """Serializer for creating leads"""
    answer_serializer = LeadSerializer
    
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    zip_code = serializers.CharField(source='postal_code', required=False, allow_null=True)
    
    class Meta:
        model = Lead
        fields = [
            'organization', 'name', 'organization_name', 'job_title',
            'email', 'phone', 'source', 'qualification_status',
            'assigned_to_id', 'lead_score', 'estimated_value',
            'tags', 'notes', 'campaign', 'referrer',
            'address', 'city', 'state', 'postal_code', 'zip_code', 'country'
        ]
        extra_kwargs = {
            'organization': {'required': False}  # Will be set from request context
        }
    
    def create(self, validated_data):
        """Create the lead in the first stage of the pipeline"""
        organization = validated_data.pop('organization', None)
        if not organization:
            raise serializers.ValidationError({
                'organization': 'Organization is required. Please ensure you have an active profile.'
            })
        
        # Ignored if it isn't an employee of the organization
        validated_data['assigned_to'] = Employee.objects.filter(
            id=validated_data.pop('assigned_to_id', None),
            organization=organization
        ).first()
        
        request = self.context.get('request')
        return sales_pipeline.create_lead(
            organization,
            user=request.user if request else None,
            **validated_data
        )
    
    def validate_email(self, value):
        """Validate email format and uniqueness within organization"""
        if not value:
            return value
        
        organization = self.initial_data.get('organization')
        if organization:
            # Check if lead with this email exists in the organization
            if Lead.objects.filter(
                organization_id=organization,
                email__iexact=value,
                is_converted=False  # Only check unconverted leads
            ).exists():
                raise serializers.ValidationError(
                    "A lead with this email already exists in your organization."
                )
        
        return value.lower()
    
    def validate_phone(self, value):
        """Validate phone number format"""
        if not value:
            return value
        
        # Remove common separators
        cleaned = value.replace('-', '').replace(' ', '').replace('(', '').replace(')', '')
        digits_only = cleaned.replace('+', '')
        
        # Check if it's mostly digits
        if not digits_only.isdigit():
            raise serializers.ValidationError(
                "Phone number should only contain digits, spaces, hyphens, parentheses, and a leading +."
            )
        
        # Check minimum length (relaxed to 3 digits for international formats)
        if len(digits_only) < 3:
            raise serializers.ValidationError(
                "Phone number must be at least 3 digits."
            )
        
        return value
    
    def validate_lead_score(self, value):
        """Validate lead score is between 0 and 100"""
        if value is not None:
            if value < 0 or value > 100:
                raise serializers.ValidationError(
                    "Lead score must be between 0 and 100."
                )
        return value
    
    def validate_estimated_value(self, value):
        """Validate estimated value is positive"""
        if value is not None and value < 0:
            raise serializers.ValidationError(
                "Estimated value cannot be negative."
            )
        return value
    
    def validate(self, attrs):
        """Object-level validation"""
        # Ensure at least name or organization_name is provided
        if not attrs.get('name') and not attrs.get('organization_name'):
            raise serializers.ValidationError(
                "Either 'name' or 'organization_name' must be provided."
            )
        
        # Ensure at least email or phone is provided
        if not attrs.get('email') and not attrs.get('phone'):
            raise serializers.ValidationError(
                "Either 'email' or 'phone' must be provided for contact."
            )
        
        return attrs


class LeadUpdateSerializer(FullAnswerMixin, serializers.ModelSerializer):
    """Serializer for updating leads"""
    answer_serializer = LeadSerializer
    
    assigned_to_id = RelatedIdField(Employee, required=False, allow_null=True)
    stage_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    
    class Meta:
        model = Lead
        fields = [
            'name', 'organization_name', 'job_title', 'email', 'phone',
            'status', 'source', 'qualification_status',
            'assigned_to_id', 'stage_id', 'lead_score', 'estimated_value',
            'tags', 'notes', 'campaign', 'referrer',
            'address', 'city', 'state', 'postal_code', 'country'
        ]
    
    def update(self, instance, validated_data):
        """Custom update to handle stage_id"""
        stage_id = validated_data.pop('stage_id', None)
        if stage_id is not None:
            stage = PipelineStage.objects.filter(
                id=stage_id,
                pipeline__organization=instance.organization
            ).first()
            if stage:
                request = self.context.get('request')
                sales_pipeline.set_lead_stage(instance, stage, user=request.user if request else None)
            else:
                logger.error(f"Cannot update lead {instance.id} to stage {stage_id}: stage not found")
        
        return super().update(instance, validated_data)


class ConvertLeadSerializer(serializers.Serializer):
    """Serializer for converting lead to customer"""
    customer_type = serializers.ChoiceField(
        choices=['individual', 'business'],
        default='business'
    )
    assigned_to_id = RelatedIdField(Employee, required=False, allow_null=True)
    
    def validate(self, attrs):
        lead = self.context['lead']
        if lead.is_converted:
            raise serializers.ValidationError("Lead has already been converted.")
        return attrs
    
    def save(self):
        lead = self.context['lead']
        return sales_pipeline.convert_lead_to_customer(
            lead,
            user=self.context['request'].user,
            history_notes='Automatically moved to Closed Won after conversion to customer',
            customer_type=self.validated_data['customer_type'],
            assigned_to_id=self.validated_data.get('assigned_to_id')
        )
