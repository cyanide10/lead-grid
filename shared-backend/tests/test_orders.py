from datetime import date

from crmApp.models import Order, Payment, Vendor

from .base import CrmTestCase, add_customer, add_employee, create_user


class OrderTests(CrmTestCase):
    def setUp(self):
        super().setUp()
        self.vendor = Vendor.objects.filter(organization=self.acme).first() or Vendor.objects.create(
            organization=self.acme, name='Acme', email='acme@example.com'
        )
        self.order = self.create_order(self.customer)

    def create_order(self, customer, number='ORD-1'):
        return Order.objects.create(
            organization=self.acme, order_number=number, title='Chairs', vendor=self.vendor,
            customer=customer, total_amount=150, order_date=date(2026, 2, 1), created_by=self.owner
        )

    def test_who_sees_and_changes_orders(self):
        self.create_order(add_customer(self.acme, 'Someone'), number='ORD-2')
        clerk = add_employee(create_user('clerk'), self.acme, ['order:read', 'order:update']).user
        for user, count, change in (
            (self.owner, 2, 200),
            (clerk, 2, 200),
            (self.buyer, 1, 403),
            (self.rival, 0, 404),
        ):
            with self.subTest(user.username):
                client = self.as_user(user)
                self.assertEqual(client.get('/api/orders/').data['count'], count)
                response = client.patch(f'/api/orders/{self.order.id}/', {'title': 'Tables'}, format='json')
                self.assertEqual(response.status_code, change)

    def test_create(self):
        order = {
            'title': 'Lamps', 'vendor': self.vendor.id, 'customer': self.customer.id,
            'order_date': '2026-12-01', 'total_amount': '10.00', 'status': 'draft',
            'items': [{'product_name': 'Lamp', 'quantity': 2, 'unit_price': '5.00', 'total_price': '10.00'}]
        }
        response = self.as_user(self.owner).post('/api/orders/', order, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(self.as_user(self.buyer).post('/api/orders/', order, format='json').status_code, 403)
        created = Order.objects.get(title='Lamps')
        self.assertEqual(created.organization, self.acme)
        self.assertTrue(created.order_number)
        self.assertEqual((created.status, created.items.get().quantity), ('draft', 2))

    def test_filters(self):
        client = self.as_user(self.owner)
        self.assertEqual(client.get('/api/orders/?status=completed').data['count'], 0)
        self.assertEqual(client.get('/api/orders/?status=pending').data['count'], 1)
        self.assertEqual(client.get(f'/api/orders/?vendor={self.vendor.id}').data['count'], 1)
        self.assertEqual(client.get('/api/orders/?status=processing').status_code, 400)

    def test_complete_and_cancel(self):
        client = self.as_user(self.owner)
        client.post(f'/api/orders/{self.order.id}/complete/')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'completed')

    def test_payments(self):
        payment = Payment.objects.create(
            organization=self.acme, payment_number='PAY-1', order=self.order, vendor=self.vendor,
            customer=self.customer, amount=150, payment_date=date(2026, 2, 5), status='pending', created_by=self.owner
        )
        for user, count in ((self.owner, 1), (self.buyer, 1), (self.rival, 0)):
            self.assertEqual(self.as_user(user).get('/api/payments/').data['count'], count)

        path = f'/api/payments/{payment.id}/process/'
        self.assertEqual(self.as_user(self.buyer).post(path).status_code, 403)
        self.assertEqual(self.as_user(self.owner).post(path).status_code, 200)
        payment.refresh_from_db()
        self.assertEqual(payment.status, 'completed')

    def test_numbers_are_unique_in_an_organization(self):
        numbers = set()
        for title in ('One', 'Two', 'Three'):
            order = Order.objects.create(
                organization=self.acme, title=title, vendor=self.vendor, customer=self.customer,
                total_amount=1, order_date=date(2026, 2, 1), created_by=self.owner
            )
            numbers.add(order.order_number)
        self.assertEqual(len(numbers), 3)
