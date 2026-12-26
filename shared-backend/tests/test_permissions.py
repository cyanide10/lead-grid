from crmApp.models import Customer, Deal, Lead, Permission, UserProfile
from crmApp.services import RBACService

from .base import CrmTestCase, add_employee, create_user


class PermissionTests(CrmTestCase):
    def setUp(self):
        super().setUp()
        self.lead = self.create_lead()
        self.path = f'/api/leads/{self.lead.id}/'

    def test_owner_may_do_everything(self):
        client = self.as_user(self.owner)
        self.assertEqual(client.patch(self.path, {'name': 'New'}, format='json').status_code, 200)
        self.assertEqual(client.delete(self.path).status_code, 204)

    def test_employee_may_do_what_their_role_allows(self):
        client = self.as_user(self.employee.user)
        self.assertEqual(client.get(self.path).status_code, 200)
        self.assertEqual(client.patch(self.path, {'name': 'New'}, format='json').status_code, 200)
        self.assertEqual(client.delete(self.path).status_code, 403)
        self.assertEqual(client.post('/api/leads/', {'name': 'A', 'email': 'a@example.com'}, format='json').status_code, 403)
        self.assertEqual(Lead.objects.get().name, 'New')

    def test_employee_without_role_may_change_nothing(self):
        client = self.as_user(add_employee(create_user('newcomer'), self.acme).user)
        self.assertEqual(client.patch(self.path, {'name': 'New'}, format='json').status_code, 403)

    def test_without_active_profile(self):
        UserProfile.objects.filter(user=self.employee.user).update(status='inactive')
        client = self.as_user(self.employee.user)
        self.assertEqual(client.get(self.path).status_code, 404)
        self.assertEqual(client.post('/api/leads/', {'name': 'A', 'email': 'a@example.com'}, format='json').status_code, 403)

    def test_rbac_service(self):
        def is_allowed(user, resource, action, organization=self.acme):
            return RBACService.check_permission(user, organization, resource, action)

        self.assertTrue(is_allowed(self.owner, 'lead', 'delete'))
        self.assertFalse(is_allowed(self.owner, 'lead', 'read', self.beta))
        self.assertTrue(is_allowed(self.employee.user, 'lead', 'update'))
        self.assertFalse(is_allowed(self.employee.user, 'lead', 'delete'))
        self.assertFalse(is_allowed(self.buyer, 'lead', 'read'))

    def test_restore_default_permissions(self):
        path = '/api/permissions/fix_missing_permissions/'
        Permission.objects.filter(organization=self.acme).delete()
        client = self.as_user(self.owner)
        self.assertGreater(client.post(path).data['total_created'], 0)
        self.assertTrue(Permission.objects.filter(organization=self.acme, resource='customer', action='read').exists())
        self.assertEqual(client.post(path).data['total_created'], 0)


class TenantIsolationTests(CrmTestCase):
    """Nobody can see or change the records of another organization."""

    def test_records_of_other_organizations(self):
        lead = self.create_lead()
        deal = Deal.objects.create(
            organization=self.acme, title='Deal', customer=self.customer, value=100,
            stage=self.get_stage('Lead'), pipeline=self.get_stage('Lead').pipeline
        )
        client = self.as_user(self.rival)
        for path in (
            f'/api/leads/{lead.id}/',
            f'/api/deals/{deal.id}/',
            f'/api/customers/{self.customer.id}/',
            f'/api/employees/{self.employee.id}/',
            f'/api/organizations/{self.acme.id}/',
        ):
            with self.subTest(path):
                self.assertEqual(client.get(path).status_code, 404)
                self.assertEqual(client.patch(path, {}, format='json').status_code, 404)
                self.assertEqual(client.delete(path).status_code, 404)
        for path in ('/api/leads/', '/api/deals/', '/api/customers/', '/api/employees/'):
            with self.subTest(path):
                self.assertEqual(client.get(path).data['count'], 0)

    def test_customers_are_created_in_the_own_organization(self):
        response = self.as_user(self.rival).post(
            '/api/customers/', {'name': 'New', 'email': 'n@example.com', 'organization': self.acme.id}, format='json'
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Customer.objects.get(email='n@example.com').organization, self.beta)
