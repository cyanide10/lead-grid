from django.core.files.uploadedfile import SimpleUploadedFile

from crmApp.models import JitsiCallSession, UserPresence

from .base import CrmTestCase


class CallTests(CrmTestCase):
    def call(self):
        response = self.as_user(self.owner).post(
            '/api/jitsi-calls/initiate_call/',
            {'recipient_id': self.employee.user.id, 'call_type': 'video'},
            format='json'
        )
        self.assertEqual(response.status_code, 201)
        return JitsiCallSession.objects.get()

    def send(self, user, call, action):
        return self.as_user(user).post(f'/api/jitsi-calls/{call.id}/update_status/', {'action': action}, format='json')

    def test_answer_and_end(self):
        call = self.call()
        client = self.as_user(self.employee.user)
        self.assertEqual(client.get('/api/jitsi-calls/active_calls/').status_code, 200)

        self.assertEqual(self.send(self.employee.user, call, 'answer').status_code, 200)
        call.refresh_from_db()
        self.assertEqual(call.status, 'active')
        self.assertEqual(UserPresence.objects.get(user=self.owner).status, 'busy')

        # Being online doesn't make them available for other calls
        self.assertEqual(client.post('/api/user-presence/heartbeat/').status_code, 200)
        self.assertEqual(UserPresence.objects.get(user=self.employee.user).status, 'busy')

        self.assertEqual(self.send(self.owner, call, 'end').status_code, 200)
        call.refresh_from_db()
        self.assertEqual(call.status, 'completed')
        self.assertEqual(UserPresence.objects.get(user=self.owner).status, 'online')

    def test_reject(self):
        call = self.call()
        self.assertEqual(self.send(self.employee.user, call, 'reject').status_code, 200)
        call.refresh_from_db()
        self.assertEqual(call.status, 'rejected')

    def test_calls_of_other_organizations(self):
        call = self.call()
        client = self.as_user(self.rival)
        self.assertEqual(client.get(f'/api/jitsi-calls/{call.id}/').status_code, 404)
        self.assertEqual(self.send(self.rival, call, 'end').status_code, 404)

    def test_upload_recording(self):
        call = self.call()
        path = f'/api/jitsi-calls/{call.id}/upload_recording/'
        client = self.as_user(self.owner)

        text = SimpleUploadedFile('notes.txt', b'text')
        self.assertEqual(client.post(path, {'recording': text}, format='multipart').status_code, 400)

        video = SimpleUploadedFile('call.webm', b'video', content_type='video/webm')
        response = client.post(path, {'recording': video}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        call.refresh_from_db()
        self.addCleanup(call.recording_file.delete, save=False)
        self.assertTrue(call.recording_file.name.endswith('.webm'))
        self.assertIn(call.recording_file.url, response.data['recording_url'])

    def test_presence(self):
        client = self.as_user(self.owner)
        path = '/api/user-presence/update_my_status/'
        self.assertEqual(client.post(path, {'status': 'away', 'status_message': 'Lunch'}, format='json').status_code, 200)
        presence = UserPresence.objects.get(user=self.owner)
        self.assertEqual((presence.status, presence.status_message), ('away', 'Lunch'))
        self.assertEqual(client.post(path, {'status': 'nonsense'}, format='json').status_code, 400)
