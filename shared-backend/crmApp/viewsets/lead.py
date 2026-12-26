"""
Lead ViewSet
"""

import logging

from django.db.models import Avg, Count, Sum
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from crmApp.exceptions import handle_unexpected_errors
from crmApp.models import Employee, Lead
from crmApp.serializers import (
    DealSerializer,
    LeadSerializer,
    LeadCreateSerializer,
    LeadUpdateSerializer,
    LeadListSerializer,
    ConvertLeadSerializer,
)
from crmApp.services import sales_pipeline
from crmApp.viewsets.mixins import (
    ActionSerializerMixin,
    OrganizationFilterMixin,
    QueryFilterMixin,
    ResourcePermissionMixin,
)

logger = logging.getLogger(__name__)


class LeadViewSet(
    ActionSerializerMixin,
    ResourcePermissionMixin,
    OrganizationFilterMixin,
    QueryFilterMixin,
    viewsets.ModelViewSet,
):
    """
    ViewSet for Lead management.
    """
    resource = 'lead'
    queryset = Lead.objects.select_related('organization', 'assigned_to', 'converted_by')
    serializer_class = LeadSerializer
    serializer_classes = {
        'list': LeadListSerializer,
        'create': LeadCreateSerializer,
        'update': LeadUpdateSerializer,
        'convert': ConvertLeadSerializer,
    }
    
    def get_queryset(self):
        """
        Leads of the user's organization.
        Query parameters: organization, status, search, assigned_to, qualification_status,
        source, is_converted.
        """
        queryset = self.filter_by_organization(super().get_queryset(), self.request)
        for field in ('status', 'qualification_status', 'source'):
            queryset = self.apply_status_filter(queryset, self.request, field)
        queryset = self.apply_search_filter(queryset, self.request, ['name', 'email', 'organization_name'])
        queryset = self.apply_assigned_to_filter(queryset, self.request)
        return self.apply_boolean_filter(queryset, self.request, 'is_converted')
    
    def perform_create(self, serializer):
        try:
            serializer.save(organization=self.get_own_organization())
        except Exception as e:
            logger.error(f"Failed to create lead: {e}", exc_info=True)
            raise ValidationError({'detail': f'Failed to create lead: {e}'}) from e
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get lead statistics"""
        queryset = self.get_queryset().order_by()
        totals = queryset.aggregate(
            count=Count('id'),
            average_score=Avg('lead_score'),
            value=Sum('estimated_value')
        )
        by_status = dict(queryset.values_list('qualification_status').annotate(Count('id')))
        converted = queryset.filter(is_converted=True).count()
        
        return Response({
            'totalLeads': totals['count'],
            'statusCounts': {
                **{key: by_status.get(key, 0) for key in ('new', 'contacted', 'qualified', 'unqualified')},
                'converted': converted,
                'lost': by_status.get('lost', 0),
            },
            'averageScore': round(totals['average_score'] or 0, 2),
            'totalEstimatedValue': float(totals['value'] or 0),
            'conversionRate': round(converted / totals['count'] * 100, 2) if totals['count'] else 0,
            'by_source': dict(queryset.values_list('source').annotate(Count('id')))
        })
    
    @action(detail=True, methods=['post'])
    def convert(self, request, pk=None):
        """Convert lead to customer - requires lead:update permission"""
        lead = self.get_object()
        
        serializer = ConvertLeadSerializer(
            data=request.data,
            context={'lead': lead, 'request': request, 'organization': lead.organization}
        )
        serializer.is_valid(raise_exception=True)
        customer = serializer.save()
        
        return Response({
            'message': 'Lead converted successfully.',
            'customer_id': customer.id,
            'lead': LeadSerializer(lead).data
        }, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['post'])
    def qualify(self, request, pk=None):
        """Mark lead as qualified - requires lead:update permission"""
        lead = self.get_object()
        
        lead.qualification_status = 'qualified'
        lead.save()
        
        return Response({
            'message': 'Lead qualified successfully.',
            'lead': LeadSerializer(lead).data
        })
    
    @action(detail=True, methods=['post'])
    def disqualify(self, request, pk=None):
        """Mark lead as unqualified - requires lead:update permission"""
        lead = self.get_object()
        
        lead.qualification_status = 'unqualified'
        lead.save()
        
        return Response({
            'message': 'Lead disqualified.',
            'lead': LeadSerializer(lead).data
        })
    
    @action(detail=True, methods=['get'])
    def activities(self, request, pk=None):
        """Get all activities for a lead. Not implemented yet: the list is always empty"""
        self.get_object()
        return Response({'results': [], 'count': 0})
    
    @action(detail=True, methods=['post'])
    def add_activity(self, request, pk=None):
        """Add an activity to a lead - requires lead:update permission"""
        lead = self.get_object()
        
        # For now, just acknowledge the activity
        # TODO: Implement Activity model and tracking
        activity_type = request.data.get('type', 'note')
        description = request.data.get('description', '')
        
        # You can store in notes field temporarily
        current_notes = lead.notes or ''
        timestamp = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
        new_note = f"[{timestamp}] {activity_type}: {description}\n"
        lead.notes = new_note + current_notes
        lead.save()
        
        return Response({
            'message': 'Activity added successfully.',
            'activity': {
                'id': f'temp-{timezone.now().timestamp()}',
                'type': activity_type,
                'description': description,
                'created_at': timezone.now().isoformat(),
            }
        })
    
    @action(detail=True, methods=['post'])
    def update_score(self, request, pk=None):
        """Update lead score - requires lead:update permission"""
        lead = self.get_object()
        
        new_score = request.data.get('score')
        reason = request.data.get('reason', '')
        
        if new_score is None:
            return Response(
                {'error': 'Score is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            new_score = int(new_score)
            if new_score < 0 or new_score > 100:
                return Response(
                    {'error': 'Score must be between 0 and 100'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except (ValueError, TypeError):
            return Response(
                {'error': 'Score must be a valid number'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        old_score = lead.lead_score
        lead.lead_score = new_score
        
        # Log the score change in notes
        if reason:
            timestamp = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            score_note = f"[{timestamp}] Score updated: {old_score} → {new_score}. Reason: {reason}\n"
            lead.notes = score_note + (lead.notes or '')
        
        lead.save()
        
        return Response({
            'message': 'Lead score updated successfully.',
            'lead': LeadSerializer(lead).data
        })
    
    @action(detail=True, methods=['post'])
    def assign(self, request, pk=None):
        """Assign lead to an employee - requires lead:update permission"""
        lead = self.get_object()
        
        assigned_to_id = request.data.get('assigned_to')
        
        if not assigned_to_id:
            return Response(
                {'error': 'assigned_to is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validate that the employee exists and belongs to the organization
        try:
            employee = Employee.objects.get(
                id=assigned_to_id,
                organization_id=lead.organization_id,
                status='active'
            )
        except Employee.DoesNotExist:
            return Response(
                {'error': 'Employee not found or not in the same organization'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        lead.assigned_to = employee
        lead.save()
        
        return Response({
            'message': 'Lead assigned successfully.',
            'lead': LeadSerializer(lead).data
        })
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors(error='Failed to move lead: {e}', details=None)
    def move_stage(self, request, pk=None):
        """
        Move lead to a different stage, given by stage_id, stage_key or stage_name,
        or to the first stage if there is no such stage. Requires lead:update permission.
        """
        lead = self.get_object()
        
        stage_id = request.data.get('stage_id')
        stage = sales_pipeline.get_stage(
            lead.organization,
            stage_id=stage_id,
            key=request.data.get('stage_key'),
            name=request.data.get('stage_name')
        ) or sales_pipeline.get_first_stage(lead.organization)
        if not stage:
            return Response(
                {'error': f'Stage with ID {stage_id} not found and could not create default pipeline'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        previous_stage = lead.stage.name if lead.stage else 'None'
        sales_pipeline.move_lead(
            lead,
            stage,
            user=request.user,
            notes=request.data.get('notes', f'Moved from {previous_stage} to {stage.name}')
        )
        
        return Response({
            'message': 'Lead moved to new stage.',
            'lead': LeadSerializer(lead).data
        })
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors(error='Failed to convert lead to deal: {e}', details=None)
    def convert_to_deal(self, request, pk=None):
        """
        Convert lead to a deal in the stage given by stage_id or stage_key.
        Requires lead:update and deal:create permissions.
        """
        lead = self.get_object()
        
        stage_id = request.data.get('stage_id')
        stage_key = request.data.get('stage_key')
        if not stage_key and not stage_id:
            return Response(
                {'error': 'Either stage_key or stage_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        self.check_permission(request, 'deal', 'create', organization=lead.organization)
        
        stage = sales_pipeline.get_stage(lead.organization, stage_id=stage_id, key=stage_key)
        if not stage:
            return Response(
                {'error': 'Stage not found or could not be created'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        deal = sales_pipeline.convert_lead_to_deal(lead, stage)
        
        return Response({
            'message': f'Lead converted to deal and moved to {stage.name} stage.',
            'deal': DealSerializer(deal).data,
            'lead': LeadSerializer(lead).data
        }, status=status.HTTP_201_CREATED)
