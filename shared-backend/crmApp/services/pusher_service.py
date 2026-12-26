"""
Real-time updates through Pusher. Every user listens to a private channel of their own.
"""

import logging
from functools import wraps

from django.conf import settings

logger = logging.getLogger(__name__)

try:
    import pusher
except ImportError:
    pusher = None
    logger.warning("Pusher package not installed. Real-time updates will be disabled.")

# Pusher's limit for one request
MAX_CHANNELS = 100


def _best_effort(send):
    """
    Decorator for sending updates: skip them if Pusher isn't set up, and only log
    errors, because what the update is about has already been saved.
    """
    @wraps(send)
    def wrapper(self, *args, **kwargs):
        if not self.pusher:
            return
        try:
            send(self, *args, **kwargs)
        except Exception as e:
            logger.error(f"Pusher: {send.__name__} failed: {e}", exc_info=True)
    return wrapper


def _isoformat(moment):
    return moment.isoformat() if moment else None


class PusherService:
    """Sends the updates. Use the instance at the end of this module."""

    def __init__(self):
        self._pusher = None

    @property
    def pusher(self):
        """The Pusher client, or None if Pusher isn't installed or configured."""
        if self._pusher is None and pusher:
            credentials = {
                'app_id': settings.PUSHER_APP_ID,
                'key': settings.PUSHER_KEY,
                'secret': settings.PUSHER_SECRET,
            }
            if not all(credentials.values()):
                logger.warning("Pusher credentials not configured. Real-time updates will be disabled.")
                return None
            try:
                self._pusher = pusher.Pusher(**credentials, cluster=settings.PUSHER_CLUSTER, ssl=True)
            except Exception as e:
                logger.error(f"Failed to initialize Pusher: {e}")
        return self._pusher

    def _trigger(self, user_ids, event, data):
        """Send an event to these users, once each."""
        channels = [f'private-user-{user_id}' for user_id in dict.fromkeys(user_ids)]
        for start in range(0, len(channels), MAX_CHANNELS):
            self.pusher.trigger(channels[start:start + MAX_CHANNELS], event, data)

    # Messages

    @_best_effort
    def send_message(self, message, conversation):
        """Show a new message to its recipient, and to the sender so that they see it right away."""
        sender = message.sender
        self._trigger([message.recipient_id, sender.id], 'new-message', {
            'message': {
                'id': message.id,
                'sender_id': sender.id,
                'recipient_id': message.recipient_id,
                'content': message.content,
                'subject': message.subject,
                'created_at': _isoformat(message.created_at),
                'is_read': message.is_read,
                'organization_id': message.organization_id,
            },
            'sender': {
                'id': sender.id,
                'email': sender.email,
                'first_name': sender.first_name,
                'last_name': sender.last_name,
            },
        })
        self._trigger([message.recipient_id], 'conversation-updated', {
            'conversation_id': conversation.id,
            'last_message': {
                'content': message.content,
                'created_at': _isoformat(message.created_at),
            },
            'sender_id': sender.id,
            'message': {
                'sender_id': sender.id,
                'recipient_id': message.recipient_id,
            },
        })

    @_best_effort
    def mark_message_read(self, message, user):
        """Tell the sender that their message was read."""
        self._trigger([message.sender_id], 'message-read', {
            'message_id': message.id,
            'read_by': user.id,
            'read_at': _isoformat(message.read_at),
        })

    @_best_effort
    def send_unread_count_update(self, user, unread_count):
        self._trigger([user.id], 'unread-count-updated', {'unread_count': unread_count})

    # Issues

    @_best_effort
    def send_issue_created(self, issue, user_ids):
        self._trigger(user_ids, 'issue-created', {
            'issue': {
                **self._issue_data(issue),
                'organization_name': issue.organization.name,
                'created_at': _isoformat(issue.created_at),
            }
        })

    @_best_effort
    def send_issue_updated(self, issue, user_ids, old_status):
        """
        Args:
            old_status: The status before the update. If it changed, an event of its own is sent too.
        """
        status_changed = old_status != issue.status
        self._trigger(user_ids, 'issue-updated', {
            'issue': {
                **self._issue_data(issue),
                'updated_at': _isoformat(issue.updated_at),
            },
            'old_status': old_status if status_changed else None,
        })
        if status_changed:
            self._trigger(user_ids, 'issue-status-changed', {
                'issue': {
                    'id': issue.id,
                    'issue_number': issue.issue_number,
                    'status': issue.status,
                    'old_status': old_status,
                    'title': issue.title,
                }
            })

    @staticmethod
    def _issue_data(issue):
        return {
            'id': issue.id,
            'issue_number': issue.issue_number,
            'title': issue.title,
            'description': issue.description,
            'status': issue.status,
            'priority': issue.priority,
            'category': issue.category,
            'organization_id': issue.organization_id,
            'synced_to_linear': issue.synced_to_linear,
            'linear_issue_url': issue.linear_issue_url,
        }


pusher_service = PusherService()
