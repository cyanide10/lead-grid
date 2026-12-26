import hashlib
import hmac
import time
from unittest.mock import patch

from django.test import override_settings
from rest_framework.test import APIClient

from crmApp.models import TelegramUser
from crmApp.services.gemini_service import GeminiService

from .base import PASSWORD, CrmTestCase, add_employee

CHAT = 7000000001


def sign(data, token='test-token'):
    """Sign data like the Telegram Login Widget."""
    text = '\n'.join(f'{key}={value}' for key, value in sorted(data.items()))
    key = hashlib.sha256(token.encode()).digest()
    return {**data, 'hash': hmac.new(key, text.encode(), hashlib.sha256).hexdigest()}


class TelegramTests(CrmTestCase):
    def send(self, text, chat=CHAT):
        """Send a message to the bot, and get its answers."""
        self.http.reset_mock()
        response = APIClient().post('/api/telegram/webhook/', {'update_id': 1, 'message': {
            'message_id': 5, 'text': text, 'chat': {'id': chat, 'type': 'private'},
            'from': {'id': chat, 'first_name': 'Tele', 'username': 'tele'},
        }}, format='json', HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN='telegram-secret')
        self.assertEqual(response.status_code, 200)
        return '\n'.join(self.get_calls('sendMessage'))

    def get_calls(self, method):
        return [
            call.kwargs['json'].get('text', '')
            for call in self.http.call_args_list
            if call.kwargs['url'].endswith(f'/{method}')
        ]

    def get_link(self, user, **data):
        return self.as_user(user).post('/api/telegram/generate-link/', data, format='json').data

    def get_account(self):
        return TelegramUser.objects.get(chat_id=CHAT)


class BotSignInTests(TelegramTests):
    def test_with_the_link(self):
        link = self.get_link(self.owner)
        start = link['telegram_link'].split('?start=')[1]
        self.assertLessEqual(len(start), 64)  # Telegram's limit
        self.assertIn('Authenticated successfully', self.send(f'/start {start}'))
        self.assertEqual(self.get_account().user, self.owner)

        # It works only once
        self.assertIn('Invalid or expired code', self.send(f"/start {link['auth_code']}", chat=CHAT + 1))

    def test_with_a_profile(self):
        """The bot uses the profile that the link is for, not the active one."""
        employee = add_employee(self.rival, self.acme, ['lead:read'])
        self.send(f"/start {self.get_link(self.rival, profile_id=employee.user_profile_id)['auth_code']}")
        self.assertIn('<b>Organization:</b> Acme', self.send('/permissions'))

        profile = self.rival.user_profiles.get(profile_type='vendor')
        self.assertIn('Profile switched', self.send(f'/switch {profile.id}'))
        self.assertIn('<b>Organization:</b> Beta', self.send('/permissions'))

        foreign = self.owner.user_profiles.get()
        self.assertIn('not found', self.send(f'/switch {foreign.id}'))

    def test_with_the_password(self):
        self.send('/start')
        self.assertIn('Please enter your password', self.send(self.owner.email))
        self.assertIn('Incorrect password', self.send('wrong'))
        self.assertIn('Authentication successful', self.send(PASSWORD))
        self.assertEqual(self.get_account().user, self.owner)
        self.assertEqual(len(self.get_calls('deleteMessage')), 1)

    def test_forged_link(self):
        """Such links were accepted when the bot has no token."""
        for token in ('test-token', ''):
            with self.subTest(token), override_settings(TG_BOT_TOKEN=token):
                text = f'auth_{self.owner.id}_{self.owner.user_profiles.get().id}_{int(time.time())}'
                signature = hmac.new(token.encode(), text.encode(), hashlib.sha256).hexdigest()
                self.send(f'/start {text}_{signature}')
                self.assertIsNone(self.get_account().user)

    def test_logout(self):
        self.send(f"/start {self.get_link(self.owner)['auth_code']}")
        self.send('/logout')
        account = self.get_account()
        self.assertEqual((account.user, account.selected_profile, account.is_authenticated), (None, None, False))
        self.assertIn('authenticate first', self.send('/permissions'))

    def test_permissions_of_an_employee(self):
        self.send(f"/start {self.get_link(self.employee.user)['auth_code']}")
        self.assertIn('<b>Lead:</b> update, view', self.send('/permissions'))


class BotAssistantTests(TelegramTests):
    def test_answer(self):
        """The assistant gets the earlier messages, and its answer arrives whatever is in it."""
        questions = []

        async def chat_stream(self, message, user, conversation_history, telegram_user):
            questions.append((message, user.username, [entry['content'] for entry in conversation_history]))
            yield 'Total < 5 & '
            yield 'mail info@example.com'

        self.send(f"/start {self.get_link(self.owner)['auth_code']}")
        with patch.object(GeminiService, 'chat_stream', chat_stream):
            self.assertEqual(self.send('First'), 'Total &lt; 5 &amp; mail info@example.com')
            self.send('Second')
        self.assertEqual(questions, [
            ('First', 'owner', []),
            ('Second', 'owner', ['First', 'Total < 5 & mail info@example.com']),
        ])


class LoginWidgetTests(TelegramTests):
    def sign_in(self, data):
        return APIClient().post('/api/telegram/auth/', data, format='json')

    def test_link_and_sign_in(self):
        data = sign({'id': CHAT, 'first_name': 'Tele', 'auth_date': int(time.time())})
        self.assertFalse(self.sign_in(data).data['success'])

        link = {'telegram_id': CHAT, 'email': self.owner.email, 'password': 'wrong'}
        path = '/api/telegram/link/'
        self.assertEqual(APIClient().post(path, link, format='json').status_code, 401)
        self.assertEqual(APIClient().post(path, {**link, 'password': PASSWORD}, format='json').status_code, 200)

        response = self.sign_in(data)
        self.assertEqual(response.data['user']['email'], self.owner.email)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(client.get('/api/users/me/').status_code, 200)

    def test_refused(self):
        TelegramUser.objects.create(chat_id=CHAT, user=self.owner, is_authenticated=True)
        data = {'id': CHAT, 'first_name': 'Tele', 'auth_date': int(time.time())}
        self.assertEqual(self.sign_in(sign(data, 'other-token')).status_code, 400)
        self.assertEqual(self.sign_in(sign({**data, 'auth_date': int(time.time()) - 200000})).status_code, 400)
        with override_settings(TG_BOT_TOKEN=''):
            self.assertEqual(self.sign_in(sign(data, '')).status_code, 400)


class PhoneCodeTests(TelegramTests):
    phone = '+8801711111111'

    def send_code(self):
        response = self.as_user(self.owner).post(
            '/api/telegram/send-verification-code/', {'phone_number': self.phone}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        return response.data['verification_code']

    def verify(self, code):
        return APIClient().post('/api/telegram/verify-phone-code/', {
            'phone_number': self.phone, 'verification_code': code, 'telegram_chat_id': CHAT
        }, format='json')

    def test_link_account(self):
        code = self.send_code()
        self.assertEqual(self.verify(code).status_code, 200)
        self.assertEqual(self.get_account().user, self.owner)
        self.assertEqual(self.verify(code).status_code, 400)

    def test_guessing_is_limited(self):
        code = self.send_code()
        wrong = '000000' if code != '000000' else '000001'
        for _ in range(5):
            self.assertEqual(self.verify(wrong).status_code, 400)
        self.assertEqual(self.verify(code).status_code, 400)

    def test_check_does_not_tell_the_right_code(self):
        code = self.send_code()
        path = '/api/telegram/check-verification-code/'
        answers = [APIClient().get(path, {'phone': self.phone, 'code': guess}).data for guess in (code, '999999')]
        self.assertEqual(answers[0], answers[1])
