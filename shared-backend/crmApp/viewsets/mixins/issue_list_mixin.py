"""
Mixin for listing the issues that have to do with a record.
"""

from crmApp.serializers import IssueListSerializer


class IssueListMixin:
    
    def get_issue_list(self, issues, filters):
        """
        Get a response with a page of issues, the newest first.
        
        Args:
            issues: Queryset of Issue
            filters: Names of the fields that can be filtered with a query parameter
        """
        for name in filters:
            value = self.request.query_params.get(name)
            if value:
                issues = issues.filter(**{name: value})
        
        page = self.paginate_queryset(issues.select_related(
            'organization', 'vendor', 'order', 'assigned_to', 'resolved_by', 'raised_by_customer'
        ).order_by('-created_at'))
        return self.get_paginated_response(IssueListSerializer(page, many=True).data)
