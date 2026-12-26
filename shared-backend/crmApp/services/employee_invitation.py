"""
Inviting employees to an organization
"""

from dataclasses import dataclass
from typing import Optional

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import get_random_string

from crmApp.models import Employee, Role, User, UserOrganization, UserProfile


class InvitationError(Exception):
    """The person can't be invited. The message is meant for the user."""


@dataclass
class Invitation:
    employee: Employee
    message: str
    # Only for people who had no account yet
    temporary_password: Optional[str] = None

    @property
    def user_created(self) -> bool:
        return self.temporary_password is not None


@transaction.atomic
def invite_employee(organization, *, email, first_name, last_name, phone=None, **employee_fields) -> Invitation:
    """
    Make someone an employee of the organization, creating their account if they have none.

    Args:
        employee_fields: Other Employee fields, such as department, job_title, role_id or hire_date.

    Raises:
        InvitationError: They already work for this organization, or there is no such role.
        ValueError: They are an active employee of another organization (see Employee.save).
    """
    role_id = employee_fields.get('role_id')
    if role_id and not Role.objects.filter(id=role_id, organization=organization).exists():
        raise InvitationError('Role not found')

    user = User.objects.filter(email=email).first()
    temporary_password = None

    if user:
        if Employee.objects.filter(organization=organization, user=user).exists():
            raise InvitationError(f'{user.full_name} is already an employee in this organization')
        message = f'Existing user {user.full_name} added as employee'
    else:
        username = _username_for(email)
        temporary_password = get_random_string(12)
        user = User.objects.create_user(
            username=username,
            email=email,
            password=temporary_password,
            first_name=first_name,
            last_name=last_name,
            phone=phone,
        )
        message = 'New user created and invited as employee'

    membership, _ = UserOrganization.objects.get_or_create(
        user=user,
        organization=organization,
        defaults={'is_owner': False, 'is_active': True},
    )
    if not membership.is_active:
        membership.is_active = True
        membership.save()

    employee = Employee.objects.create(
        organization=organization,
        user=user,
        user_profile=_employee_profile(user, organization),
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone or user.phone,
        status='active',
        **employee_fields,
    )
    return Invitation(employee, message, temporary_password)


def _username_for(email):
    username = email.split('@')[0]
    if User.objects.filter(username=username).exists():
        username = f'{username}_{get_random_string(4)}'
    return username


def _employee_profile(user, organization):
    """The user's employee profile, pointing to this organization. A user has at most one."""
    profile, created = UserProfile.objects.get_or_create(
        user=user,
        profile_type='employee',
        defaults={
            'organization': organization,
            'is_primary': False,
            'status': 'active',
            'activated_at': timezone.now(),
        },
    )
    if not created:
        profile.organization = organization
        profile.status = 'active'
        profile.activated_at = profile.activated_at or timezone.now()
        profile.deactivated_at = None
        profile.save()
    return profile
