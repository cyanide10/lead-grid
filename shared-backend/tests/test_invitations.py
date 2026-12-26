from crmApp.models import Employee, User, UserProfile

from .base import CrmTestCase, create_role, create_user


class InvitationTests(CrmTestCase):
    def invite(self, email, **fields):
        return self.as_user(self.owner).post('/api/employees/invite/', {
            'email': email, 'first_name': 'New', 'last_name': 'Colleague', **fields
        }, format='json')

    def test_someone_without_an_account(self):
        role = create_role(self.acme, 'Sales', ['lead:read'])
        response = self.invite('new@example.com', role_id=role.id)
        self.assertEqual(response.status_code, 201)

        user = User.objects.get(email='new@example.com')
        self.assertTrue(user.check_password(response.data['temporary_password']))
        self.assertEqual(Employee.objects.get(user=user).role, role)
        self.assertEqual(self.as_user(user).get('/api/leads/').status_code, 200)

    def test_someone_with_an_account(self):
        """Everyone who signs up has an employee profile without an organization."""
        user = create_user('colleague')
        UserProfile.objects.create(user=user, profile_type='employee', status='active')
        response = self.invite(user.email)
        self.assertEqual(response.status_code, 201)
        self.assertNotIn('temporary_password', response.data)
        self.assertEqual(UserProfile.objects.get(user=user).organization, self.acme)

    def test_someone_who_works_elsewhere(self):
        UserProfile.objects.filter(user=self.employee.user).update(organization=self.beta)
        Employee.objects.filter(pk=self.employee.pk).update(organization=self.beta)
        self.assertEqual(self.invite(self.employee.user.email).status_code, 400)

    def test_unknown_role_leaves_nothing_behind(self):
        self.assertEqual(self.invite('new@example.com', role_id=9999).status_code, 400)
        self.assertFalse(User.objects.filter(email='new@example.com').exists())


class EmployeeInvitationEndpointTests(CrmTestCase):
    """/api/employee-invitations/ is for people who already have an account."""

    def test_add_and_remove(self):
        user = create_user('colleague')
        UserProfile.objects.create(user=user, profile_type='employee', status='active')
        client = self.as_user(self.owner)
        invitation = {'email': user.email, 'organization_id': self.acme.id}
        path = '/api/employee-invitations/invite_employee/'
        self.assertEqual(client.post(path, invitation, format='json').status_code, 201)
        self.assertEqual(client.post(path, invitation, format='json').status_code, 400)
        self.assertEqual(Employee.objects.get(user=user).status, 'active')

        response = client.post(
            '/api/employee-invitations/remove_employee/',
            {'user_id': user.id, 'organization_id': self.acme.id},
            format='json'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Employee.objects.get(user=user).status, 'inactive')
        self.assertEqual(UserProfile.objects.get(user=user).status, 'inactive')

    def test_only_owners(self):
        invitation = {'email': self.buyer.email, 'organization_id': self.acme.id}
        for user in (self.rival, self.employee.user, self.buyer):
            response = self.as_user(user).post(
                '/api/employee-invitations/invite_employee/', invitation, format='json'
            )
            self.assertEqual(response.status_code, 403)
