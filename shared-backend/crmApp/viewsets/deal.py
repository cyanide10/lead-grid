"""
Deal, Pipeline, and PipelineStage ViewSets
"""

import logging

from django.db.models import Count, Q, Sum
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response

from crmApp.models import Pipeline, PipelineStage, Deal
from crmApp.serializers import (
    PipelineSerializer,
    PipelineStageSerializer,
    DealSerializer,
    DealCreateSerializer,
    DealUpdateSerializer,
    DealListSerializer,
)
from crmApp.services import sales_pipeline
from crmApp.utils.queries import count_by
from crmApp.viewsets.mixins import (
    ActionSerializerMixin,
    OrganizationFilterMixin,
    QueryFilterMixin,
    ResourcePermissionMixin,
)

logger = logging.getLogger(__name__)


class PipelineSettingsMixin(ResourcePermissionMixin, OrganizationFilterMixin):
    """
    Vendors and employees can view their organization's pipelines.
    Changing them, in any way, needs the permission settings:update.
    """
    resource = 'settings'
    
    def get_required_permission(self):
        return 'update' if super().get_required_permission() else None


class PipelineViewSet(PipelineSettingsMixin, viewsets.ModelViewSet):
    """
    ViewSet for Pipeline management.
    """
    queryset = Pipeline.objects.prefetch_related('stages')
    serializer_class = PipelineSerializer
    
    def get_queryset(self):
        """
        Pipelines of the user's organization.
        Query parameters: organization, active_only ('true').
        """
        queryset = self.filter_by_organization(super().get_queryset(), self.request)
        if self.request.query_params.get('active_only', '').lower() == 'true':
            queryset = queryset.filter(is_active=True)
        return queryset
    
    def perform_create(self, serializer):
        serializer.save(organization=self.get_own_organization())
    
    @action(detail=True, methods=['post'])
    def set_default(self, request, pk=None):
        """Set pipeline as default for organization"""
        pipeline = self.get_object()
        
        # Remove default from other pipelines
        Pipeline.objects.filter(
            organization=pipeline.organization,
            is_default=True
        ).update(is_default=False)
        
        # Set this as default
        pipeline.is_default = True
        pipeline.save()
        
        return Response({
            'message': 'Pipeline set as default.',
            'pipeline': PipelineSerializer(pipeline).data
        })
    
    @action(detail=True, methods=['post'])
    def reorder_stages(self, request, pk=None):
        """Bulk reorder pipeline stages"""
        pipeline = self.get_object()
        stages_data = request.data.get('stages', [])
        
        if not stages_data:
            return Response(
                {'error': 'stages array is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Update each stage's order
            updated_stages = []
            for stage_data in stages_data:
                stage_id = stage_data.get('id')
                new_order = stage_data.get('order')
                
                if stage_id is None or new_order is None:
                    return Response(
                        {'error': 'Each stage must have id and order'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                try:
                    stage = PipelineStage.objects.get(id=stage_id, pipeline=pipeline)
                    stage.order = new_order
                    stage.save()
                    updated_stages.append(stage)
                except PipelineStage.DoesNotExist:
                    return Response(
                        {'error': f'Stage with id {stage_id} not found in this pipeline'},
                        status=status.HTTP_404_NOT_FOUND
                    )
            
            return Response({
                'message': 'Stages reordered successfully.',
                'stages': PipelineStageSerializer(updated_stages, many=True).data
            })
        except Exception as e:
            logger.error(f"Error reordering stages: {str(e)}")
            return Response(
                {'error': 'An error occurred while reordering stages'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PipelineStageViewSet(PipelineSettingsMixin, viewsets.ModelViewSet):
    """
    ViewSet for PipelineStage management.
    """
    queryset = PipelineStage.objects.select_related('pipeline').order_by('order')
    serializer_class = PipelineStageSerializer
    
    def get_queryset(self):
        """Query parameters: pipeline"""
        queryset = super().get_queryset().filter(
            pipeline__organization_id__in=self.get_accessible_organization_ids(self.request.user)
        )
        pipeline_id = self.request.query_params.get('pipeline')
        return queryset.filter(pipeline_id=pipeline_id) if pipeline_id else queryset
    
    def get_object_organization(self, stage):
        return stage.pipeline.organization
    
    @action(detail=True, methods=['post'])
    def reorder(self, request, pk=None):
        """Reorder stage position"""
        stage = self.get_object()
        new_order = request.data.get('order')
        
        if new_order is not None:
            stage.order = new_order
            stage.save()
            
            return Response({
                'message': 'Stage reordered successfully.',
                'stage': PipelineStageSerializer(stage).data
            })
        
        return Response(
            {'error': 'order is required'},
            status=status.HTTP_400_BAD_REQUEST
        )


class DealViewSet(
    ActionSerializerMixin,
    ResourcePermissionMixin,
    OrganizationFilterMixin,
    QueryFilterMixin,
    viewsets.ModelViewSet,
):
    """
    ViewSet for Deal management.
    """
    resource = 'deal'
    queryset = Deal.objects.select_related('organization', 'customer', 'pipeline', 'stage', 'assigned_to')
    serializer_class = DealSerializer
    serializer_classes = {
        'list': DealListSerializer,
        'create': DealCreateSerializer,
        'update': DealUpdateSerializer,
    }
    
    def get_queryset(self):
        """
        Deals of the user's organization.
        Query parameters: organization, status, search, assigned_to, pipeline, stage,
        priority, is_won, is_lost.
        """
        queryset = self.filter_by_organization(super().get_queryset(), self.request)
        queryset = self.apply_status_filter(queryset, self.request)
        queryset = self.apply_search_filter(queryset, self.request, ['title', 'customer__name'])
        queryset = self.apply_assigned_to_filter(queryset, self.request)
        for field in ('pipeline', 'stage', 'priority'):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        for field in ('is_won', 'is_lost'):
            queryset = self.apply_boolean_filter(queryset, self.request, field)
        return queryset
    
    def create(self, request, *args, **kwargs):
        """Create a deal in the user's organization - requires deal:create permission"""
        self.check_requested_organization(self.get_own_organization())
        return super().create(request, *args, **kwargs)
    
    def perform_create(self, serializer):
        serializer.save(organization=self.get_own_organization())
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get deal statistics"""
        queryset = self.get_queryset()
        
        is_open = Q(is_won=False, is_lost=False)
        totals = queryset.aggregate(
            total=Sum('value'),
            won=Sum('value', filter=Q(is_won=True)),
            open=Sum('value', filter=is_open),
            expected=Sum('expected_revenue')
        )
        by_stage = queryset.exclude(stage=None).order_by().values('stage__name').annotate(
            count=Count('id'),
            total_value=Sum('value')
        )
        
        return Response({
            'total_deals': queryset.count(),
            'total_value': float(totals['total'] or 0),
            'won_value': float(totals['won'] or 0),
            'open_value': float(totals['open'] or 0),
            'expected_revenue': float(totals['expected'] or 0),
            'won': queryset.filter(is_won=True).count(),
            'lost': queryset.filter(is_lost=True).count(),
            'open': queryset.filter(is_open).count(),
            'by_stage': [{
                'stage_name': stage['stage__name'],
                'count': stage['count'],
                'total_value': float(stage['total_value'] or 0)
            } for stage in by_stage],
            'by_priority': count_by(queryset, 'priority')
        })
    
    @action(detail=True, methods=['post'])
    def move_stage(self, request, pk=None):
        """Move deal to another stage - requires deal:update permission"""
        deal = self.get_object()
        
        stage_id = request.data.get('stage_id')
        if not stage_id:
            return Response(
                {'error': 'stage_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            stage = PipelineStage.objects.get(id=stage_id, pipeline=deal.pipeline)
        except PipelineStage.DoesNotExist:
            return Response(
                {'error': 'Stage not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        sales_pipeline.move_deal(deal, stage)
        
        return Response({
            'message': 'Deal moved to new stage.',
            'deal': DealSerializer(deal).data
        })
    
    @action(detail=True, methods=['post'])
    def mark_won(self, request, pk=None):
        """Mark deal as won - requires deal:update permission"""
        deal = self.get_object()
        sales_pipeline.close_deal(deal, won=True)
        
        return Response({
            'message': 'Deal marked as won.',
            'deal': DealSerializer(deal).data
        })
    
    @action(detail=True, methods=['post'])
    def mark_lost(self, request, pk=None):
        """Mark deal as lost - requires deal:update permission"""
        deal = self.get_object()
        sales_pipeline.close_deal(deal, won=False, lost_reason=request.data.get('lost_reason'))
        
        return Response({
            'message': 'Deal marked as lost.',
            'deal': DealSerializer(deal).data
        })
    
    @action(detail=True, methods=['post'])
    def reopen(self, request, pk=None):
        """Reopen a closed deal - requires deal:update permission"""
        deal = self.get_object()
        
        sales_pipeline.reopen_deal(deal)
        deal.status = 'active'  # Not 'open', as when a deal is moved out of the won stage
        deal.save()
        
        return Response({
            'message': 'Deal reopened.',
            'deal': DealSerializer(deal).data
        })
