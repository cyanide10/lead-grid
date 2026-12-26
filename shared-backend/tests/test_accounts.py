from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from crmApp.models import User

from .base import PASSWORD, CrmTestCase, add_employee, create_user


class SignInTests(CrmTestCase):
    def test_sign_up_and_sign_in(self):
        client = APIClient()
        new_user = {
            'email': 'new@example.com',
            'username': 'new',
            'first_name': 'New',
            'last_name': 'Person',
            'password': PASSWORD,
            'password_confirm': PASSWORD,
        }
        self.assertEqual(client.post('/api/users/', new_user, format='json').status_code, 201)

        response = client.post('/api/auth/login/', {'username': 'new', 'password': PASSWORD}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user']['email'], 'new@example.com')

    def test_wrong_password(self):
        response = APIClient().post(
            '/api/auth/login/', {'username': 'owner', 'password': 'wrong'}, format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_password_is_not_logged(self):
        with self.assertLogs('crmApp', 'DEBUG') as logs:
            APIClient().post('/api/auth/login/', {'username': 'owner', 'password': PASSWORD}, format='json')
            APIClient().post('/api/auth/login/', {'username': 'owner', 'password': 'wr0ng-secret'}, format='json')
        self.assertNotIn(PASSWORD, str(logs.output))
        self.assertNotIn('wr0ng-secret', str(logs.output))

    def test_web_and_android_tokens(self):
        self.assertEqual(self.as_user(self.owner).get('/api/users/me/').data['email'], 'owner@example.com')

        token = Token.objects.create(user=self.owner)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.assertEqual(client.get('/api/users/me/').data['email'], 'owner@example.com')

        self.assertEqual(APIClient().get('/api/users/me/').status_code, 401)

    def test_change_password(self):
        change = {'old_password': PASSWORD, 'new_password': 'N3w-pass-word', 'new_password_confirm': 'N3w-pass-word'}
        for path in ('/api/auth/change-password/', '/api/users/change_password/'):
            with self.subTest(path):
                user = create_user(f'user{len(path)}')
                client = self.as_user(user)
                wrong = {**change, 'old_password': 'wrong'}
                self.assertEqual(client.post(path, wrong, format='json').status_code, 400)
                self.assertEqual(client.post(path, change, format='json').status_code, 200)
                self.assertTrue(User.objects.get(pk=user.pk).check_password('N3w-pass-word'))


class ProfileTests(CrmTestCase):
    def test_select_role(self):
        """Someone who owns Beta and works at Acme sees the data of the profile they chose."""
        self.create_lead(self.acme, name='Lead of Acme')
        self.create_lead(self.beta, name='Lead of Beta')
        client = self.as_user(self.rival)
        self.assertEqual([lead['name'] for lead in client.get('/api/leads/').data['results']], ['Lead of Beta'])

        employee = add_employee(self.rival, self.acme, ['lead:read'])
        self.rival.user_profiles.filter(profile_type='vendor').update(is_primary=False)
        response = client.post(
            '/api/auth/role-selection/select_role/', {'profile_id': employee.user_profile_id}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual([lead['name'] for lead in client.get('/api/leads/').data['results']], ['Lead of Acme'])

        vendor_profile = self.rival.user_profiles.get(profile_type='vendor')
        client.post('/api/auth/role-selection/select_role/', {'profile_id': vendor_profile.id}, format='json')
        self.assertEqual([lead['name'] for lead in client.get('/api/leads/').data['results']], ['Lead of Beta'])

    def test_cannot_select_the_profile_of_others(self):
        profile = self.owner.user_profiles.get()
        response = self.as_user(self.rival).post(
            '/api/auth/role-selection/select_role/', {'profile_id': profile.id}, format='json'
        )
        self.assertIn(response.status_code, (400, 403, 404))
        self.assertEqual(self.rival.user_profiles.get(is_primary=True).organization, self.beta)

    def test_only_the_owner_changes_the_organization(self):
        path = f'/api/organizations/{self.acme.id}/'
        change = {'description': 'New'}
        self.assertEqual(self.as_user(self.owner).patch(path, change, format='json').status_code, 200)
        self.assertEqual(self.as_user(self.employee.user).patch(path, change, format='json').status_code, 403)
        self.assertEqual(self.as_user(self.rival).patch(path, change, format='json').status_code, 404)
