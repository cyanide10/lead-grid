"""
Mixin for what the members of an organization share: its staff, roles and activities.
"""

from .organization_mixins import MembershipMixin
from .permission_mixins import ResourcePermissionMixin


class MemberResourceMixin(MembershipMixin, ResourcePermissionMixin):
    """
    Like ResourcePermissionMixin, for viewsets that show the records of all
    organizations the user is a member of, whichever profile they are working with.
    """
    
    def get_own_organization(self):
        return self.get_member_organization()
