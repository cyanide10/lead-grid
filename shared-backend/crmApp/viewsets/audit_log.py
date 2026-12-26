"""
ViewSet for Audit Logs (Activity Feed)
"""

from collections import defaultdict
from datetime import timedelta

from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.models import AuditLog
from crmApp.serializers.audit_log import AuditLogListSerializer, AuditLogSerializer
from crmApp.utils.queries import count_by
from crmApp.viewsets.mixins import ActionSerializerMixin, OrganizationFilterMixin, QueryFilterMixin


class AuditLogViewSet(
    ActionSerializerMixin,
    OrganizationFilterMixin,
    QueryFilterMixin,
    viewsets.ReadOnlyModelViewSet,
):
    """
    ViewSet for viewing audit logs (activity feed).
    Read-only - audit logs cannot be created/updated/deleted via API.
    """
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    serializer_classes = {'list': AuditLogListSerializer}
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """
        Filter audit logs by user's accessible organizations.
        """
        queryset = self.filter_by_organization(AuditLog.objects.all(), self.request)
        queryset = self.apply_filters(queryset, {
            'action': 'action',
            'resource_type': 'resource_type',
            'user_id': 'user_id',
            'profile_type': 'user_profile_type',
            'customer_id': 'related_customer_id',
            'lead_id': 'related_lead_id',
            'deal_id': 'related_deal_id',
            'start_date': 'created_at__gte',
            'end_date': 'created_at__lte',
        })
        queryset = self.apply_search_filter(
            queryset, self.request, ['description', 'resource_name', 'user_email']
        )
        return queryset.select_related(
            'organization', 'user', 'related_customer', 'related_lead', 'related_deal'
        ).order_by('-created_at')
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """
        Get audit log statistics for the current organization.
        """
        queryset = self.get_queryset()
        last_24h = timezone.now() - timedelta(hours=24)
        return Response({
            'total_logs': queryset.count(),
            'recent_activity_24h': queryset.filter(created_at__gte=last_24h).count(),
            'by_action': self._count_with_labels(queryset, 'action'),
            'by_resource': self._count_with_labels(queryset, 'resource_type'),
            'by_profile_type': count_by(queryset, 'user_profile_type', ['vendor', 'employee', 'customer']),
        })
    
    def _count_with_labels(self, queryset, field):
        """Count the logs that have each value in a field, leaving out values that none has."""
        labels = dict(AuditLog._meta.get_field(field).choices)
        return {
            value: {'label': labels[value], 'count': count}
            for value, count in count_by(queryset, field).items() if count
        }
    
    @action(detail=False, methods=['get'])
    def recent(self, request):
        """
        Get recent audit logs (last 50).
        """
        return Response(self.get_serializer(self.get_queryset()[:50], many=True).data)
    
    @action(detail=False, methods=['get'])
    def timeline(self, request):
        """
        Get the last 100 audit logs, grouped by date for timeline view.
        """
        timeline = defaultdict(list)
        for log in self.get_queryset()[:100]:
            timeline[log.created_at.date().isoformat()].append(AuditLogListSerializer(log).data)
        return Response(timeline)
