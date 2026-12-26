from .base import CrmTestCase


class AnswerTests(CrmTestCase):
    """The apps read the new record from the answer, also right after creating or changing it."""

    def test_answer_is_the_whole_record(self):
        client = self.as_user(self.owner)
        for path, data, change in (
            ('customers', {'name': 'Ada Lovelace', 'email': 'ada@example.com'}, {'notes': 'Called'}),
            ('leads', {'name': 'Alan Turing', 'email': 'alan@example.com'}, {'notes': 'Called'}),
            ('deals', {'title': 'Engine', 'customer': self.customer.id, 'value': '10.00'}, {'title': 'Engines'}),
            ('vendors', {'name': 'Bolts', 'email': 'bolts@example.com', 'vendor_type': 'supplier'}, {'notes': 'Called'}),
            ('activities', {'activity_type': 'note', 'title': 'Plans'}, {'title': 'New plans'}),
        ):
            with self.subTest(path):
                created = client.post(f'/api/{path}/', {'organization': self.acme.id, **data}, format='json')
                self.assertEqual(created.status_code, 201, created.data)
                record = client.get(f"/api/{path}/{created.data['id']}/").data
                self.assertEqual(created.data.keys(), record.keys())
                self.assertTrue(created.data['created_at'])

                changed = client.patch(f"/api/{path}/{record['id']}/", change, format='json')
                self.assertEqual(changed.status_code, 200, changed.data)
                self.assertEqual(changed.data.keys(), record.keys())
                self.assertEqual({key: changed.data[key] for key in change}, change)

    def test_customer_statistics(self):
        for user, total in ((self.owner, 1), (self.rival, 0)):
            with self.subTest(user.username):
                stats = self.as_user(user).get('/api/customers/stats/').data
                self.assertEqual((stats['total'], stats['by_type']['individual']), (total, total))
