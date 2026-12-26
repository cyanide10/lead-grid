"""
Middleware package for CRM application
"""

from .organization_context import OrganizationContextMiddleware, acting_as, get_current_user, set_current_user

__all__ = ['OrganizationContextMiddleware', 'acting_as', 'get_current_user', 'set_current_user']
