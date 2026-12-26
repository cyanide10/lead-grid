from crmApp.models import Message

from .base import CrmTestCase


class MessageTests(CrmTestCase):
    def send(self, sender, recipient, content='Hello', **fields):
        return self.as_user(sender).post(
            '/api/messages/send/', {'recipient_id': recipient.id, 'content': content, **fields}, format='json'
        )

    def test_send_and_read(self):
        self.assertEqual(self.send(self.owner, self.employee.user).status_code, 201)
        events = [event for _, event in self.get_pusher_events()]
        self.assertEqual(events.count('new-message'), 1)

        client = self.as_user(self.employee.user)
        self.assertEqual(client.get('/api/messages/unread_count/').data['unread_count'], 1)
        messages = client.get(f'/api/messages/with_user/?user_id={self.owner.id}').data
        self.assertEqual([message['content'] for message in messages], ['Hello'])
        self.assertEqual(client.get('/api/messages/unread_count/').data['unread_count'], 0)

    def test_customers_can_only_reply(self):
        self.assertEqual(self.send(self.buyer, self.owner).status_code, 403)
        self.assertEqual(self.send(self.owner, self.buyer).status_code, 201)
        self.assertEqual(self.send(self.buyer, self.owner).status_code, 201)
        self.assertEqual(Message.objects.get(sender=self.buyer).organization, self.acme)

    def test_sender_cannot_be_forged(self):
        self.as_user(self.employee.user).post('/api/messages/', {
            'sender': self.owner.id, 'sender_id': self.owner.id, 'recipient': self.buyer.id,
            'recipient_id': self.buyer.id, 'content': 'You are fired', 'organization': self.acme.id
        }, format='json')
        self.assertFalse(Message.objects.filter(sender=self.owner).exists())

    def test_messages_of_others_are_private(self):
        self.send(self.owner, self.employee.user)
        message = Message.objects.get()
        self.assertEqual(self.as_user(self.buyer).get(f'/api/messages/{message.id}/').status_code, 404)
        self.assertEqual(self.as_user(self.buyer).get('/api/messages/').data['count'], 0)

    def test_unknown_recipient(self):
        response = self.as_user(self.owner).post(
            '/api/messages/send/', {'recipient_id': 9999, 'content': 'Hello'}, format='json'
        )
        self.assertIn(response.status_code, (400, 404))
