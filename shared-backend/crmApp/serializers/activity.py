"""
Activity related serializers
"""

from rest_framework import serializers
from crmApp.models import Activity
from .customer import CustomerListSerializer
from .lead import LeadListSerializer
from .deal import DealListSerializer
from .employee import EmployeeListSerializer
from .mixins import FullAnswerMixin, SameOrganizationMixin


class ActivityListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for activity lists"""
    customer_name = serializers.CharField(read_only=True)
    lead_name = serializers.SerializerMethodField()
    deal_name = serializers.SerializerMethodField()
    assigned_to_name = serializers.SerializerMethodField()
    activity_type_display = serializers.CharField(source='get_activity_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = Activity
        fields = [
            'id', 'activity_type', 'activity_type_display',
            'title', 'customer', 'customer_name',
            'lead', 'lead_name', 'deal', 'deal_name',
            'assigned_to', 'assigned_to_name',
            'status', 'status_display',
            'scheduled_at', 'completed_at', 'created_at'
        ]
    
    def get_lead_name(self, obj):
        return obj.lead.name if obj.lead else None
    
    def get_deal_name(self, obj):
        return obj.deal.title if obj.deal else None
    
    def get_assigned_to_name(self, obj):
        if obj.assigned_to:
            return obj.assigned_to.full_name
        return None


class ActivitySerializer(serializers.ModelSerializer):
    """Full activity serializer"""
    customer = CustomerListSerializer(read_only=True)
    lead = LeadListSerializer(read_only=True)
    deal = DealListSerializer(read_only=True)
    assigned_to = EmployeeListSerializer(read_only=True)
    activity_type_display = serializers.CharField(source='get_activity_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = Activity
        fields = [
            'id', 'organization', 'activity_type', 'activity_type_display',
            'title', 'description',
            'customer', 'customer_name', 'lead', 'deal', 'assigned_to',
            'status', 'status_display',
            'scheduled_at', 'completed_at', 'duration_minutes',
            # Call fields
            'phone_number', 'call_duration', 'call_recording_url',
            # Email fields
            'email_subject', 'email_body', 'email_attachments',
            # Telegram fields
            'telegram_username', 'telegram_chat_id',
            # Meeting fields
            'meeting_location', 'meeting_url', 'attendees',
            # Video call fields
            'video_call_room', 'video_call_url',
            # Task fields
            'task_priority', 'task_due_date',
            # Note fields
            'is_pinned',
            # Metadata
            'created_by', 'created_at', 'updated_at'
        ]


class ActivityCreateSerializer(SameOrganizationMixin, FullAnswerMixin, serializers.ModelSerializer):
    """Serializer for creating activities"""
    answer_serializer = ActivitySerializer
    
    class Meta:
        model = Activity
        fields = [
            'activity_type', 'title', 'description',
            'customer', 'lead', 'deal', 'assigned_to',
            'status', 'scheduled_at', 'duration_minutes',
            # Call fields
            'phone_number', 'call_duration', 'call_recording_url',
            # Email fields
            'email_subject', 'email_body', 'email_attachments',
            # Telegram fields
            'telegram_username', 'telegram_chat_id',
            # Meeting fields
            'meeting_location', 'meeting_url', 'attendees',
            # Task fields
            'task_priority', 'task_due_date',
            # Note fields
            'is_pinned'
        ]


class ActivityUpdateSerializer(ActivityCreateSerializer):
    """Serializer for updating activities"""
    
    class Meta(ActivityCreateSerializer.Meta):
        fields = ActivityCreateSerializer.Meta.fields + ['completed_at']
