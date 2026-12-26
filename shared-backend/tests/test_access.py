"""
What each kind of user can't do: everything here was possible once.
"""
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crmAdmin.asgi import application
from crmApp.models import (
    Activity,
    Customer,
    Deal,
    Employee,
    Issue,
    JitsiCallSession,
    Message,
    Permission,
    Pipeline,
    Role,
    User,
    UserOrganization,
    UserProfile,
    UserRole,
    Vendor,
)
from crmApp.services import RBACService
from crmApp.services.jwt_service import JWTService

from .base import (
    CrmTestCase,
    CrmTestMixin,
    add_customer,
    add_employee,
    add_profile,
    create_role,
    create_user,
    test_settings,
)


class AccessTestCase(CrmTestCase):
    def send(self, user, method, path, data=None):
        """Send a request, and get the status of the answer."""
        return getattr(self.as_user(user), method)(f'/api/{path}', data or {}, format='json').status_code

    def get_ids(self, user, path):
        data = self.as_user(user).get(f'/api/{path}').data
        return {record['id'] for record in (data['results'] if 'results' in data else data)}


class OwnershipTests(AccessTestCase):
    """Nobody can make themselves the owner of an organization."""

    def assertNotOwner(self, user):
        self.assertFalse(UserOrganization.objects.filter(user=user, organization=self.acme, is_owner=True).exists())
        self.assertFalse(RBACService.check_permission(user, self.acme, 'employee', 'delete'))

    def test_with_a_membership(self):
        membership = {'user': self.rival.id, 'organization': self.acme.id, 'is_owner': True, 'is_active': True}
        self.assertEqual(self.send(self.rival, 'post', 'user-organizations/', membership), 403)
        self.assertNotOwner(self.rival)

        own = UserOrganization.objects.get(user=self.employee.user)
        self.assertEqual(self.send(self.employee.user, 'patch', f'user-organizations/{own.id}/', {'is_owner': True}), 403)
        self.assertNotOwner(self.employee.user)

        # Nor by moving one of their own organization
        own = UserOrganization.objects.get(user=self.rival)
        self.send(self.rival, 'patch', f'user-organizations/{own.id}/', {'organization': self.acme.id})
        self.assertNotOwner(self.rival)

    def test_with_a_profile(self):
        profile = {'profile_type': 'vendor', 'status': 'active', 'organization': self.acme.id}
        for user in (create_user('stranger'), self.employee.user, self.buyer):
            with self.subTest(user=user.username):
                self.assertEqual(self.send(user, 'post', 'user-profiles/', {**profile, 'user': user.id}), 403)
                self.assertNotOwner(user)

        own = UserProfile.objects.get(user=self.employee.user)
        self.send(self.employee.user, 'patch', f'user-profiles/{own.id}/', {'profile_type': 'vendor'})
        self.assertNotOwner(self.employee.user)

    def test_with_a_vendor_record(self):
        editor = add_employee(create_user('editor'), self.acme, ['vendor:create']).user
        vendor = {'organization': self.acme.id, 'name': 'Editor', 'email': 'editor@example.com', 'user_id': editor.id}
        self.assertEqual(self.send(editor, 'post', 'vendors/', vendor), 201)
        self.assertNotOwner(editor)


class AccountTests(AccessTestCase):
    def test_users_only_see_themselves(self):
        self.assertEqual(self.get_ids(self.employee.user, 'users/'), {self.employee.user.id})
        path = f'users/{self.owner.id}/'
        for method in ('get', 'patch', 'delete'):
            self.assertEqual(self.send(self.employee.user, method, path), 404)
        self.assertTrue(User.objects.filter(id=self.owner.id).exists())

    def test_administrators_see_everyone(self):
        administrator = create_user('administrator', is_staff=True)
        self.assertIn(self.owner.id, self.get_ids(administrator, 'users/'))

    def test_profiles_of_others(self):
        path = f'user-profiles/{UserProfile.objects.get(user=self.owner).id}/'
        self.assertEqual(self.send(self.rival, 'get', path), 404)
        self.assertEqual(self.send(self.employee.user, 'delete', path), 404)

        # Owners can switch off the profiles of their employees
        profile = UserProfile.objects.get(user=self.employee.user)
        path = f'user-profiles/{profile.id}/'
        self.assertEqual(self.send(self.rival, 'patch', path, {'status': 'inactive'}), 404)
        self.assertEqual(self.send(self.owner, 'patch', path, {'status': 'inactive'}), 200)
        profile.refresh_from_db()
        self.assertEqual(profile.status, 'inactive')


class EmployeeTests(AccessTestCase):
    """Employees can only change what their role allows."""

    def setUp(self):
        super().setUp()
        self.pipeline = Pipeline.objects.get(organization=self.acme)
        self.stage = self.get_stage('Lead')
        self.role = create_role(self.acme, 'Role', ['customer:read'])
        self.permission = Permission.objects.filter(organization=self.acme).first()
        self.activity = Activity.objects.create(
            organization=self.acme, activity_type='note', title='Note', created_by=self.owner
        )

    def get_requests(self):
        colleague = Employee.objects.create(organization=self.acme, first_name='A', last_name='B', email='a@example.com')
        return {
            'employee:create': [
                ('post', 'employees/', {
                    'organization': self.acme.id, 'first_name': 'C', 'last_name': 'D', 'email': 'c@example.com'
                }),
                ('post', 'employees/invite/', {'first_name': 'C', 'last_name': 'D', 'email': 'cd@example.com'}),
            ],
            'employee:update': [
                ('patch', f'employees/{colleague.id}/', {'first_name': 'New'}),
                ('post', f'employees/{colleague.id}/terminate/', {}),
            ],
            'employee:delete': [('delete', f'employees/{colleague.id}/', {})],
            'role:create': [
                ('post', 'roles/', {'name': 'New role'}),
                ('post', 'permissions/', {'resource': 'other', 'action': 'read'}),
            ],
            'role:update': [
                ('patch', f'roles/{self.role.id}/', {'description': 'New'}),
                ('post', f'roles/{self.role.id}/update_permissions/', {'permission_ids': [self.permission.id]}),
                ('post', 'user-roles/', {'user': self.owner.id, 'role_id': self.role.id}),
                ('post', 'user-roles/bulk_assign/', {'role_id': self.role.id, 'user_ids': [self.owner.id]}),
            ],
            'role:delete': [('delete', f'roles/{self.role.id}/', {})],
            'settings:update': [
                ('post', 'pipelines/', {'name': 'Second'}),
                ('patch', f'pipelines/{self.pipeline.id}/', {'description': 'New'}),
                ('patch', f'pipeline-stages/{self.stage.id}/', {'description': 'New'}),
                ('delete', f'pipeline-stages/{self.stage.id}/', {}),
            ],
            'activity:create': [('post', 'activities/', {'activity_type': 'note', 'title': 'New'})],
            'activity:update': [('patch', f'activities/{self.activity.id}/', {'title': 'New'})],
            'activity:delete': [('delete', f'activities/{self.activity.id}/', {})],
            'customer:create': [('post', 'customers/', {'name': 'E', 'email': 'e@example.com'})],
        }

    def test_changes_need_permission(self):
        without = add_employee(create_user('without'), self.acme).user
        for number, (permission, requests) in enumerate(self.get_requests().items()):
            allowed = create_user(f'allowed{number}')
            add_employee(allowed, self.acme, [permission])
            for method, path, data in requests:
                with self.subTest(permission=permission, method=method, path=path):
                    self.assertEqual(self.send(without, method, path, data), 403)
                    self.assertIn(self.send(allowed, method, path, data), (200, 201, 204))

    def test_owners_need_none(self):
        for requests in self.get_requests().values():
            for method, path, data in requests:
                with self.subTest(method=method, path=path):
                    self.assertIn(self.send(self.owner, method, path, data), (200, 201, 204))

    def test_own_role(self):
        manager = add_employee(create_user('manager'), self.acme, ['employee:update'])
        self.assertEqual(self.send(manager.user, 'patch', f'employees/{manager.id}/', {'role': self.role.id}), 403)
        self.assertEqual(self.send(manager.user, 'patch', f'employees/{manager.id}/', {'department': 'Sales'}), 200)
        self.assertEqual(self.send(manager.user, 'patch', f'employees/{self.employee.id}/', {'role': self.role.id}), 200)
        manager.refresh_from_db()
        self.assertNotEqual(manager.role, self.role)

    def test_inactive_roles(self):
        self.assertTrue(RBACService.check_permission(self.employee.user, self.acme, 'lead', 'update'))
        self.employee.role.is_active = False
        self.employee.role.save()
        self.assertFalse(RBACService.check_permission(self.employee.user, self.acme, 'lead', 'update'))

    def test_roles_of_other_organizations(self):
        UserRole.objects.create(
            user=self.employee.user, organization=self.acme, role=create_role(self.beta, 'Foreign', ['order:delete'])
        )
        self.assertFalse(RBACService.check_permission(self.employee.user, self.acme, 'order', 'delete'))

    def test_former_employees(self):
        user, lead = self.employee.user, self.create_lead()
        organizations = f'organizations/{self.acme.id}/'
        self.assertEqual(self.send(user, 'get', f'leads/{lead.id}/'), 200)
        self.assertEqual(self.send(self.owner, 'post', f'employees/{self.employee.id}/terminate/'), 200)
        self.assertEqual(self.send(user, 'get', f'leads/{lead.id}/'), 404)
        self.assertEqual(self.send(user, 'get', organizations), 404)
        self.assertEqual(self.get_ids(user, 'employees/'), set())

        # They get their access back with their job
        self.assertEqual(self.send(self.owner, 'patch', f'employees/{self.employee.id}/', {'status': 'active'}), 200)
        self.assertEqual(self.send(user, 'get', f'leads/{lead.id}/'), 200)
        self.assertEqual(self.send(user, 'get', organizations), 200)

    def test_employees_who_left_before_this_check_existed(self):
        Employee.objects.filter(id=self.employee.id).update(status='terminated')
        self.employee.refresh_from_db()
        self.employee.save()
        self.assertEqual(self.send(self.employee.user, 'get', f'organizations/{self.acme.id}/'), 404)

    def test_former_employees_who_own_the_organization(self):
        record = Employee.objects.create(
            organization=self.acme, user=self.owner, first_name='O', last_name='W', email='owner@example.com'
        )
        record.status = 'inactive'
        record.save()
        self.assertEqual(self.send(self.owner, 'get', f'organizations/{self.acme.id}/'), 200)


class CustomerTests(AccessTestCase):
    """Customers only see and change what is theirs."""

    def setUp(self):
        super().setUp()
        self.issue = self.create_issue(self.customer)
        self.other_issue = self.create_issue(add_customer(self.acme, 'Other'))

    def create_issue(self, customer):
        return Issue.objects.create(
            organization=self.acme, title='Broken', description='It is', raised_by_customer=customer
        )

    def test_sales_are_hidden(self):
        deal = Deal.objects.create(organization=self.acme, title='Deal', value=1, stage=self.get_stage('Lead'))
        for path in (
            f'leads/{self.create_lead().id}/',
            f'deals/{deal.id}/',
            f'pipelines/{deal.stage.pipeline_id}/',
            f'pipeline-stages/{deal.stage_id}/',
        ):
            for method in ('get', 'patch', 'delete'):
                with self.subTest(path=path, method=method):
                    self.assertIn(self.send(self.buyer, method, path), (403, 404))
            self.assertEqual(self.get_ids(self.buyer, f"{path.split('/')[0]}/"), set())

    def test_customers(self):
        other = Customer.objects.get(name='Other')
        self.assertEqual(self.get_ids(self.buyer, 'customers/'), {self.customer.id})
        self.assertEqual(self.send(self.buyer, 'get', f'customers/{self.customer.id}/'), 200)
        for method in ('get', 'patch', 'delete'):
            self.assertEqual(self.send(self.buyer, method, f'customers/{other.id}/'), 404)
        self.assertEqual(self.send(self.buyer, 'delete', f'customers/{self.customer.id}/'), 403)
        self.assertEqual(self.send(self.buyer, 'post', 'customers/', {'name': 'E', 'email': 'e@example.com'}), 403)

    def test_vendors(self):
        vendor = Vendor.objects.create(organization=self.acme, name='Vendor', email='v@example.com')
        path = f'vendors/{vendor.id}/'
        self.assertEqual(self.send(self.buyer, 'get', path), 200)
        self.assertEqual(self.send(self.buyer, 'patch', path, {'name': 'New'}), 403)
        self.assertEqual(self.send(self.buyer, 'delete', path), 403)

    def test_issues(self):
        path = f'issues/{self.issue.id}/'
        changes = {'title': 'New', 'status': 'resolved', 'assigned_to': self.employee.id}
        self.assertEqual(self.send(self.buyer, 'patch', path, changes), 200)
        self.issue.refresh_from_db()
        self.assertEqual((self.issue.title, self.issue.status, self.issue.assigned_to), ('New', 'open', None))

        self.assertEqual(self.send(self.buyer, 'post', f'{path}resolve/'), 403)
        self.assertEqual(self.send(self.buyer, 'post', f'{path}add_comment/', {'content': 'Hello'}), 201)
        for method in ('get', 'patch', 'delete'):
            self.assertEqual(self.send(self.buyer, method, f'issues/{self.other_issue.id}/'), 404)
        self.assertEqual(self.send(self.buyer, 'delete', path), 204)


class OtherOrganizationTests(AccessTestCase):
    """Organizations can't change or use each other's records."""

    def setUp(self):
        super().setUp()
        self.foreign_employee = add_employee(create_user('foreigner'), self.beta)
        self.foreign_customer = add_customer(self.beta, 'Foreign')
        self.foreign_stage = self.get_stage('Lead', self.beta)

    def test_pipeline_stages(self):
        path = f'pipeline-stages/{self.foreign_stage.id}/'
        self.assertNotIn(self.foreign_stage.id, self.get_ids(self.owner, 'pipeline-stages/'))
        for method in ('get', 'patch', 'delete'):
            self.assertEqual(self.send(self.owner, method, path), 404)
        stage = {'pipeline': self.foreign_stage.pipeline_id, 'name': 'Mine', 'order': 9, 'probability': 1}
        self.assertEqual(self.send(self.owner, 'post', 'pipeline-stages/', stage), 400)
        own = self.get_stage('Lead')
        self.assertEqual(self.send(self.owner, 'patch', f'pipeline-stages/{own.id}/', {'pipeline': stage['pipeline']}), 400)

    def test_references(self):
        lead = self.create_lead()
        deal = Deal.objects.create(organization=self.acme, title='Deal', value=1, stage=self.get_stage('Lead'))
        issue = Issue.objects.create(organization=self.acme, title='Issue', description='-')
        own = {'organization': self.acme.id}
        employee, customer = self.foreign_employee.id, self.foreign_customer.id
        role = create_role(self.beta, 'Foreign', ['lead:read']).id
        for method, path, data in (
            ('patch', f'deals/{deal.id}/', {'assigned_to': employee}),
            ('patch', f'deals/{deal.id}/', {'stage': self.foreign_stage.id}),
            ('post', 'deals/', {'title': 'New', 'value': 1, 'customer': customer}),
            ('patch', f'leads/{lead.id}/', {'assigned_to_id': employee}),
            ('patch', f'issues/{issue.id}/', {'assigned_to': employee}),
            ('post', 'activities/', {'activity_type': 'note', 'title': 'New', 'customer': customer}),
            ('post', 'customers/', {'name': 'C', 'email': 'c@example.com', 'assigned_to_id': employee}),
            ('post', 'vendors/', {**own, 'name': 'V', 'email': 'v@example.com', 'assigned_employee_id': employee}),
            ('post', 'employees/', {**own, 'first_name': 'A', 'last_name': 'B', 'email': 'a@example.com', 'role_id': role}),
            ('post', 'employees/invite/', {'first_name': 'A', 'last_name': 'B', 'email': 'a@example.com', 'role_id': role}),
            ('patch', f'employees/{self.employee.id}/', {'role': role}),
            ('post', 'user-roles/', {'user': self.employee.user.id, 'role_id': role}),
        ):
            with self.subTest(method=method, path=path, data=data):
                self.assertIn(self.send(self.owner, method, path, data), (400, 404))

    def test_moving_records(self):
        role = create_role(self.acme, 'Role', ['lead:read'])
        vendor = Vendor.objects.create(organization=self.acme, name='Vendor', email='v@example.com')
        for path, record in ((f'roles/{role.id}/', role), (f'vendors/{vendor.id}/', vendor),
                             (f'employees/{self.employee.id}/', self.employee)):
            with self.subTest(path=path):
                self.send(self.owner, 'patch', path, {'organization': self.beta.id})
                record.refresh_from_db()
                self.assertEqual(record.organization, self.acme)

    def test_vendors_and_customers(self):
        vendor = {'name': 'V', 'email': 'v@example.com', 'vendor_type': 'spy', 'organization': self.beta.id}
        self.assertEqual(self.send(self.owner, 'post', 'vendors/', vendor), 400)
        Vendor.objects.create(organization=self.beta, name='B', email='b@example.com', vendor_type='secret')
        self.assertNotIn('secret', str(self.as_user(self.owner).get('/api/vendors/types/').data))

        path = f'customers/{self.customer.id}/add_vendor/'
        self.assertEqual(self.send(self.owner, 'post', path, {'organization_id': self.beta.id}), 403)
        unassigned = Customer.objects.create(name='Unassigned', email='u@example.com')
        self.assertNotIn(unassigned.id, self.get_ids(self.owner, 'customers/'))

    def test_deleting_shared_customers(self):
        # Entering a known email address links that customer to the organization
        data = {'name': 'Buyer', 'email': self.customer.email}
        self.assertEqual(self.send(self.rival, 'post', 'customers/', data), 201)
        path = f'customers/{self.customer.id}/'
        self.assertEqual(self.send(self.rival, 'get', path), 200)

        self.assertEqual(self.send(self.rival, 'delete', path), 204)
        self.assertEqual(self.send(self.rival, 'get', path), 404)
        self.assertEqual(self.send(self.owner, 'get', path), 200)

        # The first organization can delete them, too, without taking them away from the other
        self.assertEqual(self.send(self.rival, 'post', 'customers/', data), 201)
        self.assertEqual(self.send(self.owner, 'delete', path), 204)
        self.assertEqual(self.send(self.owner, 'get', path), 404)
        self.assertEqual(self.send(self.rival, 'get', path), 200)

        self.assertEqual(self.send(self.rival, 'delete', path), 204)
        self.assertFalse(Customer.objects.filter(id=self.customer.id).exists())

    def test_staff_list(self):
        path = f'/api/employee-invitations/list_employees/?organization_id={self.acme.id}'
        self.assertEqual(self.as_user(self.rival).get(path).status_code, 404)


class MessageAndCallTests(AccessTestCase):
    def test_messages_cannot_be_changed(self):
        message = Message.objects.create(
            sender=self.owner, recipient=self.employee.user, organization=self.acme, content='Original'
        )
        for user in (self.owner, self.employee.user):
            for method in ('patch', 'put', 'delete'):
                self.assertEqual(self.send(user, method, f'messages/{message.id}/', {'content': 'New'}), 405)
        data = {'recipient_id': self.owner.id, 'content': 'Hello'}
        self.assertEqual(self.send(self.buyer, 'post', 'messages/', data), 405)

    def test_calls_of_others(self):
        call = JitsiCallSession.objects.create(
            room_name='room', call_type='video', status='active', organization=self.acme,
            initiator=self.owner, recipient=self.employee.user, participants=[self.owner.id, self.employee.user.id]
        )
        colleague = add_employee(create_user('colleague'), self.acme).user
        path = f'jitsi-calls/{call.id}/'
        for user in (colleague, self.buyer):
            with self.subTest(user=user.username):
                self.assertEqual(self.get_ids(user, 'jitsi-calls/'), set())
                self.assertEqual(self.get_ids(user, 'jitsi-calls/active_calls/'), set())
                self.assertEqual(self.send(user, 'get', path), 404)
                self.assertEqual(self.send(user, 'post', f'{path}update_status/', {'action': 'end'}), 404)
        self.assertEqual(self.send(self.owner, 'patch', path, {'status': 'completed'}), 405)
        self.assertEqual(self.send(self.employee.user, 'get', path), 200)


class TelegramEndpointTests(AccessTestCase):
    def test_webhook_needs_the_secret(self):
        for configured, sent in (('telegram-secret', ''), ('telegram-secret', 'wrong'), ('', '')):
            with self.subTest(configured=configured, sent=sent), override_settings(TG_WEBHOOK_SECRET=configured):
                response = APIClient().post(
                    '/api/telegram/webhook/', {'update_id': 1}, format='json',
                    HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=sent
                )
                self.assertEqual(response.status_code, 403)

    def test_only_administrators_set_the_webhook(self):
        path, data = 'telegram/webhook/set/', {'webhook_url': 'https://example.com/'}
        self.assertEqual(APIClient().post(f'/api/{path}', data, format='json').status_code, 401)
        self.assertEqual(self.send(self.owner, 'post', path, data), 403)
        self.assertFalse(self.http.called)

        self.assertEqual(self.send(create_user('administrator', is_staff=True), 'post', path, data), 200)
        self.assertEqual(self.http.call_args.kwargs['json']['secret_token'], 'telegram-secret')


@test_settings
@override_settings(CHANNEL_LAYERS={'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}})
class WebSocketTests(CrmTestMixin, TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.create_sample_data()

    def connect(self, user_id, subprotocols):
        async def connect():
            communicator = WebsocketCommunicator(
                application, f'/ws/video-call/{user_id}/', subprotocols=subprotocols,
                headers=[(b'host', b'testserver'), (b'origin', b'http://testserver')]
            )
            answer = await communicator.connect()
            await communicator.disconnect()
            return answer
        return async_to_sync(connect)()

    def test_only_own_calls(self):
        token = JWTService.generate_tokens_for_user(self.owner)['access']
        self.assertEqual(self.connect(self.owner.id, ['bearer', token]), (True, 'bearer'))
        for user_id, subprotocols in (
            (self.employee.user.id, ['bearer', token]),
            (self.owner.id, ['bearer', 'wrong']),
            (self.owner.id, ['bearer']),
            (self.owner.id, None),
        ):
            with self.subTest(user_id=user_id, subprotocols=subprotocols):
                self.assertFalse(self.connect(user_id, subprotocols)[0])
