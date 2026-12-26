"""
Knows who is making changes, for the audit log
"""

from contextlib import contextmanager

from asgiref.local import Local
from django.utils.deprecation import MiddlewareMixin

# Follows a request through async code and worker threads, unlike threading.local
_current = Local()


def get_current_user():
    """
    Get the user who is making the changes that are being saved (for the audit log):
    the one set with acting_as, or else the one who sent the request. None if unknown.
    """
    # Read from the request only now, because token authentication happens after the middleware
    request = getattr(_current, 'request', None)
    user = getattr(_current, 'user', None) or getattr(request, 'user', None)
    return user if user and user.is_authenticated else None


def set_current_user(user):
    """Say who makes the changes from here on, if that isn't the user who sent the request."""
    _current.user = user


@contextmanager
def acting_as(user):
    """Make changes in the name of a user while no request is being handled."""
    previous_user = getattr(_current, 'user', None)
    set_current_user(user)
    try:
        yield
    finally:
        set_current_user(previous_user)


class OrganizationContextMiddleware(MiddlewareMixin):
    """
    Remembers the request that is being handled, for get_current_user.
    
    For the profile and organization a user is working with, use utils/profile_context.py.
    They can't be looked up here, because token authentication happens after this.
    """
    
    def process_request(self, request):
        _current.request = request
    
    def process_response(self, request, response):
        _current.request = None
        set_current_user(None)
        return response
