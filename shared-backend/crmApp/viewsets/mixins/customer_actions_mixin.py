"""
Mixin for customer-related actions (notes, activities).
"""

from rest_framework.exceptions import PermissionDenied

from crmApp.models import Activity
from crmApp.services import RBACService


class CustomerActionsMixin:
    """
    The notes and activities of a customer. Users get those of their own organization,
    as others can have the same customer.
    
    Needs PermissionCheckMixin.
    """
    
    def _get_activities(self, customer):
        return Activity.objects.filter(
            customer=customer,
            organization=self.get_organization_from_request(self.request, customer)
        ).select_related('created_by').order_by('-created_at')
    
    def get_customer_notes(self, customer):
        """Get all notes for a customer, as dictionaries."""
        return [self._describe_note(note) for note in self._get_activities(customer).filter(activity_type='note')]
    
    def add_customer_note(self, customer, note_text):
        """
        Add a note to a customer.
        
        Returns:
            The note, like in get_customer_notes
            
        Raises:
            PermissionDenied: Without customer:update or activity:create permission
        """
        user = self.request.user
        organization = self.get_organization_from_request(self.request, customer)
        if not organization or not (
            RBACService.check_permission(user, organization, 'customer', 'update')
            or RBACService.check_permission(user, organization, 'activity', 'create')
        ):
            raise PermissionDenied('Permission denied. Required: customer:update or activity:create')
        
        return self._describe_note(Activity.objects.create(
            organization=organization,
            customer=customer,
            activity_type='note',
            title=f'Note for {customer.name}',
            description=note_text,
            status='completed',
            created_by=user
        ))
    
    @staticmethod
    def _describe_note(note):
        return {
            'id': note.id,
            'customer': note.customer_id,
            'user': note.created_by_id,
            'user_name': note.created_by.full_name if note.created_by else 'Unknown',
            'note': note.description,
            'created_at': note.created_at
        }
    
    def get_customer_activities(self, customer, limit=50):
        """Get the latest activities for a customer, as dictionaries."""
        return [{
            'id': activity.id,
            'customer': activity.customer_id,
            'deal': activity.deal_id,
            'activity_type': activity.activity_type,
            'subject': activity.title,
            'description': activity.description,
            'scheduled_at': activity.scheduled_at,
            'completed_at': activity.completed_at,
            'is_completed': activity.status == 'completed',
            'created_by': {
                'id': activity.created_by.id,
                'name': activity.created_by.full_name
            } if activity.created_by else None,
            'created_at': activity.created_at,
            'updated_at': activity.updated_at
        } for activity in self._get_activities(customer)[:limit]]
