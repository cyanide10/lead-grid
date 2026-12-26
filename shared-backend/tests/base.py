"""
Sample data and helpers for the tests: two organizations, Acme and Beta, each with
an owner, and Acme with an employee and a customer.
"""
import tempfile
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from crmApp.models import (
    Customer,
    CustomerOrganization,
    Employee,
    Lead,
    Permission,
    PipelineStage,
    Role,
    RolePermission,
    User,
    UserOrganization,
    UserProfile,
)
from crmApp.serializers import OrganizationCreateSerializer
from crmApp.services.jwt_service import JWTService
from crmApp.services.pusher_service import pusher_service
from crmApp.services.sales_pipeline import get_default_pipeline

PASSWORD = 'Str0ng-pass-1'


def create_user(name, **fields):
    return User.objects.create_user(
        username=name,
        email=f'{name}@example.com',
        password=PASSWORD,
        first_name=name.title(),
        last_name='Tester',
        **fields
    )


def add_profile(user, organization, profile_type, is_primary=True):
    return UserProfile.objects.create(
        user=user,
        organization=organization,
        profile_type=profile_type,
        is_primary=is_primary,
        status='active'
    )


def create_organization(name, owner):
    """Create it like the API does, with a pipeline and the default permissions."""
    serializer = OrganizationCreateSerializer(
        data={'name': name, 'email': f'{name.lower()}@example.com'},
        context={'request': SimpleNamespace(user=owner)}
    )
    serializer.is_valid(raise_exception=True)
    return serializer.save()


def create_role(organization, name, permissions):
    """
    Args:
        permissions: Such as ['lead:read', 'lead:update']
    """
    role = Role.objects.create(organization=organization, name=name, slug=name.lower())
    for text in permissions:
        resource, action = text.split(':')
        permission, _ = Permission.objects.get_or_create(
            organization=organization, resource=resource, action=action
        )
        RolePermission.objects.create(role=role, permission=permission)
    return role


def add_employee(user, organization, permissions=None):
    """Make the user an employee, with a role that has these permissions, or without a role."""
    profile = add_profile(user, organization, 'employee')
    UserOrganization.objects.create(user=user, organization=organization)
    return Employee.objects.create(
        organization=organization,
        user=user,
        user_profile=profile,
        first_name=user.first_name,
        last_name=user.last_name,
        email=user.email,
        role=create_role(organization, f'role-{user.username}', permissions) if permissions else None
    )


def add_customer(organization, name, user=None):
    customer = Customer.objects.create(
        organization=organization,
        user=user,
        name=name,
        email=user.email if user else f'{name.lower()}@example.com'
    )
    CustomerOrganization.objects.get_or_create(customer=customer, organization=organization)
    return customer


class FakeResponse:
    """What Telegram, Linear and others answer in the tests."""
    status_code = 200
    ok = True
    text = '{}'

    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data

    def raise_for_status(self):
        pass


test_settings = override_settings(
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],  # Fast
    MEDIA_ROOT=tempfile.gettempdir(),
    TG_BOT_TOKEN='test-token',
    TG_WEBHOOK_SECRET='telegram-secret',
    LINEAR_API_KEY='',
    LINEAR_WEBHOOK_SECRET='linear-secret',
    GEMINI_API_KEY='',
)


class CrmTestMixin:
    """
    Attributes:
        http: Stands for requests.post and the like. http.call_args_list has what was sent.
        pusher: The same for Pusher.
    """

    def setUp(self):
        super().setUp()
        cache.clear()
        self.http = self._replace('requests.sessions.Session.request', return_value=FakeResponse({'ok': True, 'result': {}}))
        self.pusher = MagicMock()
        self._replace_object(pusher_service, '_pusher', self.pusher)

    def _replace(self, target, **options):
        patcher = patch(target, **options)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def _replace_object(self, target, attribute, value):
        patcher = patch.object(target, attribute, value)
        self.addCleanup(patcher.stop)
        patcher.start()

    @classmethod
    def create_sample_data(cls):
        cls.owner = create_user('owner')
        cls.acme = create_organization('Acme', cls.owner)
        cls.rival = create_user('rival')
        cls.beta = create_organization('Beta', cls.rival)
        cls.employee = add_employee(
            create_user('employee'), cls.acme, ['lead:read', 'lead:update', 'deal:read', 'analytics:read']
        )
        cls.buyer = create_user('buyer')
        add_profile(cls.buyer, None, 'customer')
        cls.customer = add_customer(cls.acme, 'Buyer', cls.buyer)

    def as_user(self, user):
        """Get a client that sends requests as this user, like the web app."""
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {JWTService.generate_tokens_for_user(user)['access']}")
        return client

    def get_stage(self, name, organization=None):
        pipeline = get_default_pipeline(organization or self.acme)
        return PipelineStage.objects.get(pipeline=pipeline, name=name)

    def create_lead(self, organization=None, **fields):
        fields = {'name': 'Ada Lovelace', 'email': 'ada@example.com', 'estimated_value': 500, **fields}
        return Lead.objects.create(organization=organization or self.acme, **fields)

    def get_pusher_events(self):
        """Get what was sent through Pusher: a list of (channels, event)."""
        return [call.args[:2] for call in self.pusher.trigger.call_args_list]


@test_settings
class CrmTestCase(CrmTestMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.create_sample_data()
