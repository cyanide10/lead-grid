"""
Client Issue Views - For customers to raise issues about organizations
"""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from crmApp.exceptions import RequestError, handle_unexpected_errors
from crmApp.models import Customer, Issue, IssueComment, Order, Organization, UserProfile, Vendor
from crmApp.serializers import IssueCommentSerializer, IssueSerializer
from crmApp.services.issue_linear_service import IssueLinearService
from crmApp.services.issue_tracking import publish_issue

# What the apps call them, where that's different from the model
CATEGORIES = {'payment': 'billing'}
PRIORITIES = {'critical': 'urgent'}


def _get_issues(user):
    """The issues that the user raised as a customer, of whatever organization"""
    if not Customer.objects.filter(user=user).exists():
        raise RequestError(403, 'Only customers can access this endpoint')
    return Issue.objects.filter(
        raised_by_customer__user=user
    ).select_related(
        'organization', 'vendor', 'order', 'assigned_to', 'resolved_by', 'raised_by_customer'
    )


def _get_issue(user, issue_id):
    issue = _get_issues(user).filter(id=issue_id).first()
    if not issue:
        raise RequestError(404, f'Issue with ID {issue_id} not found or does not belong to you')
    return issue


def _choice(field, value, aliases, default):
    """The value if the field of an issue allows it, or else the default"""
    value = aliases.get(value, value)
    return value if value in dict(Issue._meta.get_field(field).choices) else default


class ClientRaiseIssueView(APIView):
    """
    Endpoint for clients to raise issues about an organization/vendor
    POST /api/client/issues/raise/
    """
    permission_classes = [IsAuthenticated]
    
    @handle_unexpected_errors()
    def post(self, request):
        """
        Raise an issue as a client about an organization
        
        Expected payload:
        {
            "organization": organization_id,
            "title": "Issue title",
            "description": "Detailed description",
            "priority": "low|medium|high|urgent",
            "category": "general|delivery|quality|billing|communication|technical|other",
            "vendor": vendor_id (optional),
            "order": order_id (optional)
        }
        """
        if not UserProfile.objects.filter(user=request.user, profile_type='customer', status='active').exists():
            raise RequestError(403, 'Only customers can raise issues through this endpoint')
        
        data = request.data
        if not data.get('title'):
            raise RequestError(400, 'title is required')
        if not data.get('organization'):
            raise RequestError(400, 'organization is required')
        organization = Organization.objects.filter(id=data['organization']).first()
        if not organization:
            raise RequestError(404, f"Organization with ID {data['organization']} not found")
        
        issue = Issue.objects.create(
            organization=organization,
            title=data['title'],
            description=data.get('description') or '',
            priority=_choice('priority', data.get('priority'), PRIORITIES, default='medium'),
            category=_choice('category', data.get('category'), CATEGORIES, default='general'),
            vendor=self._get_related(Vendor, data.get('vendor'), organization),
            order=self._get_related(Order, data.get('order'), organization),
            status='open',
            is_client_issue=True,
            raised_by_customer=self._get_or_create_customer(request.user, organization),
            created_by=request.user
        )
        linear_issue = publish_issue(issue, request.user.id, request)
        
        response_data = {
            'message': 'Issue raised successfully',
            'issue': IssueSerializer(issue).data
        }
        if linear_issue:
            response_data['message'] += ' and synced to Linear'
            response_data['linear_data'] = linear_issue
        return Response(response_data, status=status.HTTP_201_CREATED)
    
    def _get_or_create_customer(self, user, organization):
        customer, _ = Customer.objects.get_or_create(
            user=user,
            organization=organization,
            defaults={
                'user_profile': UserProfile.objects.filter(
                    user=user,
                    organization=organization,
                    profile_type='customer',
                    status='active'
                ).first(),
                'name': user.full_name,
                'first_name': user.first_name or '',
                'last_name': user.last_name or '',
                'email': user.email,
                'customer_type': 'individual',
                'status': 'active'
            }
        )
        return customer
    
    def _get_related(self, model, object_id, organization):
        """The organization's vendor or order with this ID. Anything else is ignored."""
        if not str(object_id or '').isdigit():
            return None
        return model.objects.filter(id=object_id, organization=organization).first()


class ClientIssueListView(APIView):
    """
    Endpoint for clients to list their issues
    GET /api/client/issues/
    """
    permission_classes = [IsAuthenticated]
    
    @handle_unexpected_errors()
    def get(self, request):
        """Get all issues raised by the current customer, optionally with a status or priority"""
        issues = _get_issues(request.user).order_by('-created_at')
        for field in ('status', 'priority'):
            if request.query_params.get(field):
                issues = issues.filter(**{field: request.query_params[field]})
        
        results = IssueSerializer(issues.prefetch_related('comments'), many=True).data
        return Response({'count': len(results), 'results': results})


class ClientIssueDetailView(APIView):
    """
    Endpoint for clients to view their issue details
    GET /api/client/issues/{id}/
    """
    permission_classes = [IsAuthenticated]
    
    @handle_unexpected_errors()
    def get(self, request, issue_id):
        """Get issue details with the latest changes from Linear, if it belongs to the client"""
        issue = _get_issue(request.user, issue_id)
        IssueLinearService().pull(issue)
        return Response(IssueSerializer(issue).data)


class ClientIssueCommentView(APIView):
    """
    Endpoint for clients to add comments to their issues
    POST /api/client/issues/{id}/comment/
    """
    permission_classes = [IsAuthenticated]
    
    @handle_unexpected_errors()
    def post(self, request, issue_id):
        """Add a comment to the issue"""
        issue = _get_issue(request.user, issue_id)
        content = request.data.get('comment', '').strip()
        if not content:
            raise RequestError(400, 'comment is required')
        
        comment = IssueComment.objects.create(
            issue=issue,
            author=request.user,
            author_name=issue.raised_by_customer.full_name or request.user.username,
            content=content
        )
        IssueLinearService().push_comment(comment)
        return Response({
            'message': 'Comment added successfully',
            'comment': IssueCommentSerializer(comment).data
        }, status=status.HTTP_201_CREATED)
