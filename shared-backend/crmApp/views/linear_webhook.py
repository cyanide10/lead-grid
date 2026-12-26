"""
Linear Webhook Handler
Receives webhook events from Linear for bidirectional sync
"""

import hashlib
import hmac
import logging

from django.conf import settings
from django.utils.crypto import constant_time_compare
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from crmApp.exceptions import handle_unexpected_errors
from crmApp.models import Issue
from crmApp.services.issue_linear_service import IssueLinearService

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class LinearWebhookView(APIView):
    """
    Webhook endpoint for Linear events
    POST /api/webhooks/linear/
    """
    authentication_classes = []  # Webhooks don't use standard auth
    permission_classes = []
    
    def verify_signature(self, request):
        """Check that an event comes from Linear, which signs it with the webhook's secret"""
        if not settings.LINEAR_WEBHOOK_SECRET:
            logger.error("LINEAR_WEBHOOK_SECRET not configured. Events from Linear are refused.")
            return False
        
        expected_signature = hmac.new(
            settings.LINEAR_WEBHOOK_SECRET.encode(),
            request.body,
            hashlib.sha256
        ).hexdigest()
        return constant_time_compare(expected_signature, request.headers.get('Linear-Signature', ''))
    
    @handle_unexpected_errors()
    def post(self, request):
        """
        Handle Linear webhook events. Issues that were updated or removed in Linear
        are updated in the CRM, other events are ignored.
        """
        if not self.verify_signature(request):
            logger.warning("Invalid Linear webhook signature")
            return Response({'error': 'Invalid signature'}, status=status.HTTP_401_UNAUTHORIZED)
        
        event_type = request.data.get('type')
        action = request.data.get('action')
        linear_issue = request.data.get('data', {})
        logger.info(f"Received Linear webhook: type={event_type}, action={action}, issue_id={linear_issue.get('id')}")
        
        if event_type == 'Issue':
            return self.handle_issue_event(action, linear_issue)
        if event_type == 'Comment':
            # They are fetched when the issue is opened
            return Response({'message': 'Comment event received'})
        return Response({'message': 'Event received'})
    
    def handle_issue_event(self, action, linear_issue):
        """Handle Linear Issue events"""
        if not linear_issue.get('id'):
            return Response({'message': 'No issue ID'})
        # Organizations that share a Linear team can each have a copy
        issues = Issue.objects.filter(linear_issue_id=linear_issue['id'])
        if not issues:
            return Response({'message': 'Issue not found in CRM'})
        
        for issue in issues:
            if action == 'update':
                IssueLinearService().update_from_linear(issue, linear_issue)
            elif action == 'remove':
                issue.synced_to_linear = False
                issue.linear_issue_id = None
                issue.linear_issue_url = None
                issue.save()
        return Response({'message': f'Issue {action} processed successfully'})
