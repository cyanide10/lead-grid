"""
Issue related serializers
"""

from rest_framework import serializers
from crmApp.models import Issue
from .vendor import VendorListSerializer
from .employee import EmployeeListSerializer
from .issue_comment import IssueCommentSerializer
from .mixins import FullAnswerMixin, SameOrganizationMixin


class IssueListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for issue lists"""
    vendor = VendorListSerializer(read_only=True)
    assigned_to = EmployeeListSerializer(read_only=True)
    resolved_by = EmployeeListSerializer(read_only=True)
    raised_by_customer_name = serializers.CharField(source='raised_by_customer.full_name', read_only=True, allow_null=True)
    organization_name = serializers.CharField(source='organization.name', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    order_number = serializers.CharField(source='order.order_number', read_only=True, allow_null=True)
    
    class Meta:
        model = Issue
        fields = [
            'id', 'code', 'issue_number', 'title', 'description',
            'vendor', 'order', 'order_number',
            'priority', 'priority_display', 'category', 'category_display',
            'status', 'status_display', 'assigned_to',
            'is_client_issue', 'raised_by_customer', 'raised_by_customer_name',
            'organization', 'organization_name',
            'linear_issue_id', 'linear_issue_url', 'synced_to_linear',
            'resolved_by', 'resolved_at',
            'created_at', 'updated_at'
        ]


class IssueSerializer(serializers.ModelSerializer):
    """Full issue serializer"""
    vendor = VendorListSerializer(read_only=True)
    assigned_to = EmployeeListSerializer(read_only=True)
    resolved_by = EmployeeListSerializer(read_only=True)
    raised_by_customer_name = serializers.CharField(source='raised_by_customer.full_name', read_only=True, allow_null=True)
    organization_name = serializers.CharField(source='organization.name', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    comments = IssueCommentSerializer(many=True, read_only=True)
    
    class Meta:
        model = Issue
        fields = [
            'id', 'organization', 'organization_name', 'code', 'issue_number',
            'title', 'description',
            'vendor', 'order',
            'priority', 'priority_display',
            'category', 'category_display',
            'status', 'status_display',
            'assigned_to',
            'resolved_at', 'resolved_by', 'resolution_notes',
            'is_client_issue', 'raised_by_customer', 'raised_by_customer_name',
            'created_by', 'created_at', 'updated_at',
            'linear_issue_id', 'linear_issue_url', 'linear_team_id',
            'synced_to_linear', 'last_synced_at',
            'comments'
        ]


class IssueCreateSerializer(SameOrganizationMixin, FullAnswerMixin, serializers.ModelSerializer):
    """Serializer for creating issues"""
    answer_serializer = IssueSerializer
    
    class Meta:
        model = Issue
        fields = [
            'title', 'description', 'vendor', 'order', 'organization',
            'priority', 'category', 'status', 'assigned_to',
            'raised_by_customer', 'is_client_issue'
        ]
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class IssueUpdateSerializer(SameOrganizationMixin, FullAnswerMixin, serializers.ModelSerializer):
    """Serializer for updating issues"""
    answer_serializer = IssueSerializer
    
    class Meta:
        model = Issue
        fields = [
            'title', 'description', 'vendor', 'order',
            'priority', 'category', 'status', 'assigned_to',
            'resolution_notes'
        ]


class IssueCustomerUpdateSerializer(IssueUpdateSerializer):
    """For customers: how their issue is handled is up to the organization"""
    
    class Meta(IssueUpdateSerializer.Meta):
        fields = ['title', 'description', 'vendor', 'order', 'priority', 'category']
