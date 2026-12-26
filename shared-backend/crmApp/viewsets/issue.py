"""
Issue related viewsets
"""

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from crmApp.exceptions import RequestError, handle_unexpected_errors
from crmApp.models import Customer, Employee, Issue
from crmApp.serializers import (
    CreateIssueCommentSerializer,
    IssueCommentSerializer,
    IssueCreateSerializer,
    IssueCustomerUpdateSerializer,
    IssueListSerializer,
    IssueSerializer,
    IssueUpdateSerializer,
)
from crmApp.services import IssueLinearService
from crmApp.services.issue_tracking import (
    assign_issue,
    notify_changed,
    publish_issue,
    reopen_issue,
    resolve_issue,
)
from crmApp.services.linear_service import LinearService
from crmApp.utils.profile_context import get_user_active_profile
from crmApp.utils.queries import count_by
from crmApp.viewsets.mixins import ActionSerializerMixin, ResourcePermissionMixin


class IssueViewSet(ActionSerializerMixin, ResourcePermissionMixin, viewsets.ModelViewSet):
    """
    ViewSet for Issue model.
    Customers see the issues they raised, and can edit or delete them.
    Vendors and employees see those of their organization.
    """
    resource = 'issue'
    unchecked_actions = ('create', 'add_comment')
    customer_actions = ('update', 'partial_update', 'destroy')
    serializer_class = IssueSerializer
    serializer_classes = {
        'list': IssueListSerializer,
        'create': IssueCreateSerializer,
        'update': IssueUpdateSerializer,
    }
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['vendor', 'order', 'priority', 'category', 'status', 'assigned_to', 'raised_by_customer']
    search_fields = ['issue_number', 'title', 'description']
    ordering_fields = ['created_at', 'updated_at', 'priority', 'status']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Filter issues based on user type and organization"""
        queryset = Issue.objects.select_related(
            'vendor', 'order', 'assigned_to', 'created_by', 'resolved_by',
            'raised_by_customer', 'organization'
        )
        profile = get_user_active_profile(self.request.user)
        if profile and profile.profile_type == 'customer':
            # In all organizations where they are a customer
            return queryset.filter(raised_by_customer__user=self.request.user)
        if profile and profile.organization:
            return queryset.filter(organization=profile.organization)
        return queryset.none()
    
    def get_required_permission(self):
        if self.action in self.customer_actions and self.is_customer():
            return None  # get_queryset() only has their own
        return super().get_required_permission()
    
    def get_serializer_class(self):
        serializer_class = super().get_serializer_class()
        if serializer_class is IssueUpdateSerializer and self.is_customer():
            return IssueCustomerUpdateSerializer
        return serializer_class
    
    def retrieve(self, request, *args, **kwargs):
        """Get an issue with the latest changes from Linear"""
        issue = self.get_object()
        IssueLinearService().pull(issue)
        return Response(self.get_serializer(issue).data)
    
    def perform_create(self, serializer):
        """Raise an issue, as a customer of the active organization"""
        profile = get_user_active_profile(self.request.user)
        if not profile or profile.profile_type != 'customer':
            raise PermissionDenied(
                'Only customers can raise issues. Vendors and employees can view and update existing issues.'
            )
        organization = self.get_organization_from_request(self.request)
        if not organization:
            raise ValidationError('Organization is required. Please ensure you have an active profile.')
        
        issue = serializer.save(
            organization=organization,
            is_client_issue=True,
            raised_by_customer=Customer.objects.filter(user=self.request.user, organization=organization).first()
        )
        publish_issue(issue, self.request.user.id, self.request)
    
    def update(self, request, *args, **kwargs):
        """Update an issue here and in Linear"""
        issue = self.get_object()
        old_status = issue.status
        
        serializer = self.get_serializer(issue, data=request.data, partial=kwargs.get('partial', False))
        serializer.is_valid(raise_exception=True)
        serializer.save()
        
        linear = IssueLinearService()
        if issue.synced_to_linear:
            linear_synced = linear.push_changes(issue, fields=request.data)
        else:
            linear_synced = bool(linear.copy_issue(issue, request))
        notify_changed(issue, request.user.id, old_status)
        
        response_data = serializer.data
        if linear_synced:
            response_data['linear_synced'] = True
        return Response(response_data)
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors()
    def resolve(self, request, pk=None):
        """Mark issue as resolved, optionally with resolution_notes - requires issue:update permission"""
        issue = self.get_object()
        if issue.status == 'resolved':
            raise RequestError(400, 'Issue is already resolved')
        
        old_status = issue.status
        linear_synced = resolve_issue(issue, request.user.id, request.data.get('resolution_notes'))
        
        response_data = {
            'message': 'Issue resolved successfully',
            'issue': self.get_serializer(issue).data,
            'previous_status': old_status
        }
        if linear_synced:
            response_data['message'] += ' and synced to Linear'
            response_data['linear_synced'] = True
        return Response(response_data)
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors()
    def reopen(self, request, pk=None):
        """Reopen a resolved issue - requires issue:update permission"""
        issue = self.get_object()
        old_status = issue.status
        linear_synced = reopen_issue(issue, request.user.id)
        
        response_data = {
            'message': 'Issue reopened successfully',
            'issue': self.get_serializer(issue).data,
            'previous_status': old_status
        }
        if linear_synced:
            response_data['linear_synced'] = True
        return Response(response_data)
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors()
    def add_comment(self, request, pk=None):
        """Add a comment to an issue here and in Linear"""
        issue = self.get_object()
        serializer = CreateIssueCommentSerializer(
            data={'issue': issue.id, 'content': request.data.get('content')},
            context={'request': request}
        )
        if not serializer.is_valid():
            raise RequestError(400, serializer.errors)
        comment = serializer.save()
        IssueLinearService().push_comment(comment)
        
        return Response({
            'message': 'Comment added successfully',
            'comment': IssueCommentSerializer(comment).data,
            'synced_to_linear': comment.synced_to_linear
        }, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['get'])
    @handle_unexpected_errors()
    def comments(self, request, pk=None):
        """Get all comments for an issue, including new ones from Linear"""
        issue = self.get_object()
        IssueLinearService().pull_comments(issue)
        
        comments = IssueCommentSerializer(issue.comments.order_by('created_at'), many=True).data
        return Response({'count': len(comments), 'comments': comments})
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors()
    def assign(self, request, pk=None):
        """Assign issue to an employee - requires issue:update permission"""
        issue = self.get_object()
        employee_id = request.data.get('employee_id')
        if not employee_id:
            raise RequestError(400, 'employee_id is required')
        employee = Employee.objects.filter(
            id=employee_id,
            organization=issue.organization,
            status='active'
        ).first()
        if not employee:
            raise RequestError(404, 'Employee not found or not active in this organization')
        
        assign_issue(issue, employee, request.user.id)
        return Response({
            'message': f'Issue assigned to {employee.full_name} successfully',
            'issue': self.get_serializer(issue).data
        })
    
    @action(detail=False, methods=['get'])
    @handle_unexpected_errors()
    def stats(self, request):
        """Get issue statistics"""
        queryset = self.get_queryset()
        by_source = count_by(queryset, 'is_client_issue', [True, False])
        by_sync = count_by(queryset, 'synced_to_linear', [True, False])
        return Response({
            'total': queryset.count(),
            'by_status': count_by(queryset, 'status'),
            'by_priority': count_by(queryset, 'priority'),
            'by_category': count_by(queryset, 'category'),
            'by_source': {'client_raised': by_source[True], 'internal': by_source[False]},
            'linear_sync': {'synced': by_sync[True], 'not_synced': by_sync[False]}
        })
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors()
    def sync_to_linear(self, request, pk=None):
        """Sync issue to Linear - requires issue:update permission"""
        issue = self.get_object()
        linear = IssueLinearService()
        team_id = linear.get_team_id(request, issue.organization, issue)
        if not team_id:
            raise RequestError(
                400, 'team_id is required. Either provide it in the request or configure it for your organization.'
            )
        
        success, linear_data, error = linear.sync_issue_to_linear(issue, team_id, update_existing=True)
        if not success:
            raise RequestError(500, error)
        return Response({
            'message': 'Issue synced to Linear successfully',
            'issue': self.get_serializer(issue).data,
            'linear_data': linear_data
        })
    
    @action(detail=True, methods=['post'])
    @handle_unexpected_errors()
    def sync_from_linear(self, request, pk=None):
        """Sync issue from Linear (pull latest changes) - requires issue:update permission"""
        issue = self.get_object()
        success, error = IssueLinearService().sync_issue_from_linear(issue)
        if not success:
            raise RequestError(400, error)
        return Response({
            'message': 'Issue synced from Linear successfully',
            'issue': self.get_serializer(issue).data
        })
    
    @action(detail=False, methods=['post'])
    @handle_unexpected_errors()
    def bulk_sync_to_linear(self, request):
        """Bulk sync multiple issues to Linear - requires issue:update permission"""
        organization = self.get_own_organization()
        issue_ids = request.data.get('issue_ids', [])
        if not issue_ids:
            raise RequestError(400, 'issue_ids is required')
        linear = IssueLinearService()
        team_id = linear.get_team_id(request, organization)
        if not team_id:
            raise RequestError(400, 'team_id is required')
        
        result = linear.bulk_sync_issues_to_linear(self.get_queryset().filter(id__in=issue_ids), team_id)
        return Response({
            'message': f'Bulk sync completed: {result["synced_count"]} succeeded, {result["failed_count"]} failed',
            **result
        })
    
    @action(detail=False, methods=['get'])
    @handle_unexpected_errors()
    def fetch_from_linear(self, request):
        """
        Fetch the issues of the organization's Linear team.
        Query parameters: limit, and sync=true to create or update them here too,
        which requires issue:update permission.
        """
        profile = get_user_active_profile(request.user)
        if not profile:
            raise RequestError(400, 'No active profile found')
        if profile.profile_type not in ['vendor', 'employee']:
            raise RequestError(403, 'Only vendors and employees can fetch issues from Linear')
        organization = profile.organization
        if not organization:
            raise RequestError(400, 'Organization not found')
        if not organization.linear_team_id:
            raise RequestError(400, 'Linear team ID not configured for this organization')
        
        sync = request.query_params.get('sync', 'false').lower() == 'true'
        if sync:
            self.check_permission(request, 'issue', 'update', organization=organization)
        
        result = LinearService().get_team_issues(
            team_id=organization.linear_team_id,
            limit=int(request.query_params.get('limit', 50))
        )
        linear_issues = result['nodes']
        response_data = {
            'linear_issues': linear_issues,
            'page_info': result['pageInfo'],
            'organization': {
                'id': organization.id,
                'name': organization.name,
                'linear_team_id': organization.linear_team_id
            }
        }
        fetched = f"Fetched {len(linear_issues)} issues from Linear"
        if sync:
            synced_issues = IssueLinearService().import_issues(organization, linear_issues)
            response_data['synced_issues'] = synced_issues
            response_data['message'] = f"{fetched}, synced {len(synced_issues)} to CRM"
        else:
            response_data['message'] = f"{fetched} (not synced to CRM)"
        return Response(response_data)
