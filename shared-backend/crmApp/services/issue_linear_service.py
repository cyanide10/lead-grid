"""
Service for handling Issue-Linear synchronization operations.
"""

import logging
from datetime import datetime

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from crmApp.models import Issue, IssueComment
from crmApp.services.linear_service import LinearService

logger = logging.getLogger(__name__)

# For each issue status: the types of the matching states in Linear, and what their names contain
LINEAR_STATES = {
    'open': (['unstarted', 'started'], ['todo', 'backlog', 'triage', 'open', 'new']),
    'in_progress': (['started'], ['in progress', 'in-progress', 'started', 'working', 'active']),
    'resolved': (['completed'], ['done', 'completed', 'resolved', 'fixed']),
    'closed': (['canceled', 'completed'], ['canceled', 'cancelled', 'closed']),
}


class IssueLinearService:
    """
    Service for managing Linear synchronization for issues.
    
    None of the methods raises an error if Linear can't be reached: the issue
    has already been saved, and is worth more than its copy.
    """
    
    def __init__(self):
        self.linear_service = LinearService()
    
    def get_team_id(self, request, organization=None, issue=None):
        """
        Get the ID of the Linear team for an issue: from the request, the organization,
        the issue or the settings. If none has it, it's the first team in Linear, which
        is then saved with the organization.
        
        Returns:
            Linear team ID or None
        """
        team_id = request.data.get('team_id') if getattr(request, 'data', None) else None
        if not team_id and organization:
            team_id = organization.linear_team_id or (organization.settings or {}).get('linear_team_id')
        if not team_id and issue:
            team_id = issue.linear_team_id
        return team_id or settings.LINEAR_TEAM_ID or self._get_first_team_id(organization)
    
    def _get_first_team_id(self, organization):
        if not settings.LINEAR_API_KEY:
            return None
        try:
            teams = self.linear_service.get_teams()
        except Exception as e:
            logger.warning(f"Failed to fetch Linear teams for default team ID: {e}")
            return None
        if not teams:
            return None
        
        if organization:
            organization.linear_team_id = teams[0]['id']
            organization.save(update_fields=['linear_team_id'])
        return teams[0]['id']
    
    def map_status_to_linear_state(self, status, team_id):
        """
        Get the ID of the Linear state for an issue status. The best match has the right
        type and name. Next best are the right name, the right type, and the team's default state.
        
        Returns:
            Linear state ID or None
        """
        if not team_id:
            return None
        
        types, names = LINEAR_STATES.get(status, ([], []))
        
        def has_type(state):
            return state.get('type', '').lower() in types
        
        def has_name(state):
            return any(name in state.get('name', '').lower() for name in names)
        
        try:
            states = self.linear_service.get_team_by_id(team_id).get('states', {}).get('nodes', [])
            for matches in (lambda state: has_type(state) and has_name(state), has_name, has_type):
                for state in states:
                    if matches(state):
                        return state.get('id')
            return self.linear_service.get_default_state_id(team_id)
        except Exception as e:
            logger.error(f"Error mapping status to Linear state: {e}", exc_info=True)
            return None
    
    # From the CRM to Linear
    
    def sync_issue_to_linear(self, issue, team_id, update_existing=False):
        """
        Sync issue to Linear (create or update).
        
        Args:
            issue: Issue instance
            team_id: Linear team ID
            update_existing: Whether to update the issue in Linear if it's there already
            
        Returns:
            Tuple of (success: bool, linear_data: dict or None, error: str or None)
        """
        if not team_id:
            return False, None, "Linear team ID is required for syncing"
        if not settings.LINEAR_API_KEY:
            return False, None, "LINEAR_API_KEY not configured in settings"
        
        try:
            with transaction.atomic():
                fields = {
                    'title': issue.title,
                    'description': issue.description or '',
                    'priority': self.linear_service.map_priority_to_linear(issue.priority),
                    'state_id': self.map_status_to_linear_state(issue.status, team_id),
                }
                if update_existing and issue.synced_to_linear and issue.linear_issue_id:
                    linear_data = self.linear_service.update_issue(issue_id=issue.linear_issue_id, **fields)
                else:
                    linear_data = self.linear_service.create_issue(team_id=team_id, **fields)
                    issue.linear_issue_id = linear_data['id']
                    issue.linear_issue_url = linear_data.get('url', '')
                    issue.linear_team_id = team_id
                
                issue.synced_to_linear = True
                issue.last_synced_at = timezone.now()
                issue.save()
                return True, linear_data, None
        except Exception as e:
            logger.error(f"Failed to sync issue {issue.issue_number} to Linear: {e}", exc_info=True)
            return False, None, str(e)
    
    def copy_issue(self, issue, request=None):
        """
        Create a new issue in Linear too, if a team is configured.
        
        Returns:
            Linear's data for the issue, or None
        """
        team_id = self.get_team_id(request, issue.organization, issue)
        success, linear_data, error = self.sync_issue_to_linear(issue, team_id)
        if not success:
            logger.warning(f"Issue {issue.issue_number} was not copied to Linear: {error}")
        return linear_data
    
    def push_changes(self, issue, fields=(), description=None):
        """
        Update the status of an issue in Linear, and the other fields that changed.
        
        Args:
            issue: Issue instance
            fields: Names of the changed fields. Linear has 'title', 'description' and 'priority'.
            description: What to show in Linear instead of the issue's description
            
        Returns:
            bool: Whether the issue was updated in Linear
        """
        if not (issue.synced_to_linear and issue.linear_issue_id):
            return False
        
        changes = {}
        if 'title' in fields:
            changes['title'] = issue.title
        if 'priority' in fields:
            changes['priority'] = self.linear_service.map_priority_to_linear(issue.priority)
        if description or 'description' in fields:
            changes['description'] = description or issue.description
        state_id = self.map_status_to_linear_state(issue.status, issue.linear_team_id)
        if state_id:
            changes['state_id'] = state_id
        if not changes:
            return False
        
        try:
            self.linear_service.update_issue(issue_id=issue.linear_issue_id, **changes)
        except Exception as e:
            logger.error(f"Failed to update issue {issue.issue_number} in Linear: {e}", exc_info=True)
            return False
        issue.last_synced_at = timezone.now()
        issue.save(update_fields=['last_synced_at'])
        return True
    
    def push_comment(self, comment):
        """
        Add a comment to the issue in Linear, if it's there.
        
        Returns:
            bool: Whether the comment was added
        """
        if not comment.issue.linear_issue_id:
            return False
        try:
            linear_comment = self.linear_service.create_comment(
                comment.issue.linear_issue_id,
                f"**Comment from {comment.author_name}:**\n\n{comment.content}"
            )
        except Exception as e:
            logger.error(f"Failed to add comment {comment.id} to Linear: {e}")
            return False
        # Without the ID, pull_comments would take it for a new one from Linear
        comment.linear_comment_id = linear_comment.get('id')
        comment.synced_to_linear = True
        comment.save()
        return True
    
    def bulk_sync_issues_to_linear(self, issues, team_id):
        """
        Bulk sync multiple issues to Linear.
        
        Returns:
            Dict with synced_count, failed_count, and results list
        """
        results = []
        for issue in issues:
            success, _, error = self.sync_issue_to_linear(issue, team_id, update_existing=True)
            outcome = {'status': 'success', 'linear_url': issue.linear_issue_url} if success else {'status': 'failed', 'error': error}
            results.append({'issue_id': issue.id, 'issue_number': issue.issue_number, **outcome})
        
        synced_count = sum(result['status'] == 'success' for result in results)
        return {
            'synced_count': synced_count,
            'failed_count': len(results) - synced_count,
            'results': results
        }
    
    # From Linear to the CRM
    
    def pull(self, issue):
        """Get the latest changes and comments from Linear, if the issue is there."""
        if issue.linear_issue_id:
            self.sync_issue_from_linear(issue)
            self.pull_comments(issue)
    
    def sync_issue_from_linear(self, issue):
        """
        Get the title, description and priority from Linear.
        
        Returns:
            Tuple of (success: bool, error: str or None)
        """
        if not (issue.synced_to_linear and issue.linear_issue_id):
            return False, "Issue is not synced to Linear"
        try:
            with transaction.atomic():
                self._copy_fields(issue, self.linear_service.get_issue(issue.linear_issue_id))
                issue.save()
            return True, None
        except Exception as e:
            logger.error(f"Failed to sync issue {issue.id} from Linear: {e}")
            return False, str(e)
    
    def pull_comments(self, issue):
        """Add the comments that were written in Linear, if the issue is there."""
        if not issue.linear_issue_id:
            return
        try:
            known_ids = set(issue.comments.values_list('linear_comment_id', flat=True))
            for linear_comment in self.linear_service.get_issue_comments(issue.linear_issue_id):
                if linear_comment.get('id') in known_ids:
                    continue
                author = linear_comment.get('user') or {}
                comment = IssueComment.objects.create(
                    issue=issue,
                    author_name=f"{author.get('name', 'Linear User')} (Linear)",
                    content=linear_comment.get('body', ''),
                    linear_comment_id=linear_comment.get('id'),
                    synced_to_linear=True
                )
                # Django has set it to the current time
                if linear_comment.get('createdAt'):
                    created_at = datetime.fromisoformat(linear_comment['createdAt'].replace('Z', '+00:00'))
                    IssueComment.objects.filter(id=comment.id).update(created_at=created_at)
        except Exception as e:
            logger.error(f"Failed to sync comments from Linear for issue {issue.issue_number}: {e}")
    
    def import_issues(self, organization, linear_issues):
        """
        Create or update the organization's issues that belong to these from Linear.
        One that fails is skipped.
        
        Returns:
            List of dicts with linear_id, issue_id, issue_number and action
        """
        results = []
        for linear_issue in linear_issues:
            issue = Issue.objects.filter(
                organization=organization,
                linear_issue_id=linear_issue['id']
            ).first()
            action = 'updated' if issue else 'created'
            if not issue:
                issue = Issue(
                    organization=organization,
                    category='general',
                    linear_issue_id=linear_issue['id'],
                    linear_issue_url=linear_issue.get('url', ''),
                    linear_team_id=organization.linear_team_id,
                    is_client_issue=False
                )
            issue.synced_to_linear = True
            try:
                self.update_from_linear(issue, linear_issue)
            except Exception as e:
                logger.error(f"Failed to import issue {linear_issue['id']} from Linear: {e}", exc_info=True)
                continue
            results.append({
                'linear_id': linear_issue['id'],
                'issue_id': issue.id,
                'issue_number': issue.issue_number,
                'action': action
            })
        return results
    
    @transaction.atomic
    def update_from_linear(self, issue, linear_issue):
        """Copy the fields and the status that Linear sent to the issue."""
        self._copy_fields(issue, linear_issue)
        status = self.linear_service.map_linear_state_to_crm(linear_issue.get('state') or {})
        if status:
            issue.status = status
            if status == 'resolved' and not issue.resolved_at:
                issue.resolved_at = timezone.now()
        issue.save()
    
    def _copy_fields(self, issue, linear_issue):
        if 'title' in linear_issue:
            issue.title = linear_issue['title']
        if 'description' in linear_issue:
            issue.description = linear_issue['description'] or ''
        if 'priority' in linear_issue:
            issue.priority = self.linear_service.map_linear_priority_to_crm(linear_issue['priority'])
        issue.last_synced_at = timezone.now()
