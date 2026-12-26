"""
Activity related viewsets
"""

from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from crmApp.models import Activity
from crmApp.serializers import (
    ActivitySerializer,
    ActivityListSerializer,
    ActivityCreateSerializer,
    ActivityUpdateSerializer
)
from crmApp.utils.queries import count_by
from crmApp.viewsets.mixins import ActionSerializerMixin, MemberResourceMixin


class ActivityViewSet(ActionSerializerMixin, MemberResourceMixin, viewsets.ModelViewSet):
    """
    ViewSet for Activity model.
    Everyone in an organization can view its activities; changing them needs permission.
    """
    resource = 'activity'
    serializer_class = ActivitySerializer
    serializer_classes = {
        'list': ActivityListSerializer,
        'create': ActivityCreateSerializer,
        'update': ActivityUpdateSerializer,
    }
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['organization', 'customer', 'lead', 'deal', 'activity_type', 'status', 'assigned_to']
    search_fields = ['title', 'description', 'customer_name']
    ordering_fields = ['created_at', 'updated_at', 'scheduled_at', 'completed_at']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Activities of the organizations the user is an active member of"""
        return Activity.objects.filter(
            organization_id__in=self.get_member_organization_ids()
        ).select_related('customer', 'lead', 'deal', 'assigned_to', 'created_by')
    
    def perform_create(self, serializer):
        serializer.save(organization=self.get_own_organization(), created_by=self.request.user)
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Mark activity as completed"""
        return self._set_status('completed')
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel an activity"""
        return self._set_status('cancelled')
    
    def _set_status(self, status):
        activity = self.get_object()
        activity.status = status
        activity.save()  # Also sets completed_at
        return Response(self.get_serializer(activity).data)
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get activity statistics"""
        queryset = self.get_queryset()
        return Response({
            'total': queryset.count(),
            'by_status': count_by(queryset, 'status'),
            'by_type': count_by(queryset, 'activity_type')
        })
    
    @action(detail=False, methods=['get'])
    def upcoming(self, request):
        """Get the first 10 scheduled activities from now on"""
        activities = self.get_queryset().filter(
            status='scheduled',
            scheduled_at__gte=timezone.now()
        ).order_by('scheduled_at')[:10]
        return Response(self.get_serializer(activities, many=True).data)
    
    @action(detail=False, methods=['get'])
    def overdue(self, request):
        """Get scheduled activities whose time has passed"""
        activities = self.get_queryset().filter(
            status='scheduled',
            scheduled_at__lt=timezone.now()
        ).order_by('scheduled_at')
        return Response(self.get_serializer(activities, many=True).data)
