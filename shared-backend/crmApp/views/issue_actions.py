"""
Issue Action Views - Dedicated endpoint for raising issues
"""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from crmApp.exceptions import RequestError, handle_unexpected_errors
from crmApp.models import Customer
from crmApp.serializers import IssueCreateSerializer, IssueSerializer
from crmApp.services.issue_tracking import publish_issue
from crmApp.viewsets.mixins import PermissionCheckMixin


class RaiseIssueView(APIView, PermissionCheckMixin):
    """
    Dedicated endpoint for raising a new issue with the active organization
    POST /api/issues/raise/
    """
    permission_classes = [IsAuthenticated]
    
    @handle_unexpected_errors()
    def post(self, request):
        """
        Create and raise a new issue
        
        Expected payload:
        {
            "title": "Issue title",
            "description": "Detailed description",
            "priority": "low|medium|high|urgent",
            "category": "general|delivery|quality|billing|communication|technical|other",
            "vendor": vendor_id (optional),
            "order": order_id (optional),
            "assigned_to": employee_id (optional)
        }
        """
        customers = Customer.objects.filter(user=request.user)
        if not customers.exists():
            raise RequestError(
                403, 'Only customers can raise issues. Vendors and employees can view and update existing issues.'
            )
        organization = self.get_organization_from_request(request)
        if not organization:
            raise RequestError(400, 'User must have an active organization to raise an issue')
        
        serializer = IssueCreateSerializer(
            data={**request.data, 'organization': organization.id, 'status': 'open'},
            context={'request': request, 'organization': organization}
        )
        if not serializer.is_valid():
            return Response(
                {'error': 'Validation Error', 'details': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )
        issue = serializer.save(
            is_client_issue=True,
            raised_by_customer=customers.filter(organization=organization).first() or customers.first()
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
