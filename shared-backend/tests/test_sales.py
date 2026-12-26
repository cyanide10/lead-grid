from crmApp.models import Customer, Deal, Lead, LeadStageHistory

from .base import CrmTestCase, add_customer


class LeadTests(CrmTestCase):
    def setUp(self):
        super().setUp()
        self.client = self.as_user(self.owner)

    def post(self, path, data=None):
        return self.client.post(path, data or {}, format='json')

    def move(self, lead, **stage):
        response = self.post(f'/api/leads/{lead.id}/move_stage/', stage)
        self.assertEqual(response.status_code, 200)
        lead.refresh_from_db()

    def test_change_only_the_name(self):
        lead = self.create_lead()
        response = self.client.patch(f'/api/leads/{lead.id}/', {'name': 'Grace Hopper'}, format='json')
        self.assertEqual(response.status_code, 200)
        lead.refresh_from_db()
        self.assertEqual((lead.name, lead.email), ('Grace Hopper', 'ada@example.com'))

    def test_move_by_id_key_or_name(self):
        lead = self.create_lead()
        for stage in (
            {'stage_id': self.get_stage('Qualified').id},
            {'stage_key': 'proposal'},
            {'stage_name': 'Negotiation'},
        ):
            self.move(lead, **stage)
        self.assertEqual(lead.stage, self.get_stage('Negotiation'))
        history = LeadStageHistory.objects.filter(lead=lead).order_by('id')
        self.assertEqual([entry.stage.name for entry in history], ['Qualified', 'Proposal', 'Negotiation'])

    def test_stage_of_another_organization(self):
        lead = self.create_lead()
        self.move(lead, stage_id=self.get_stage('Proposal', self.beta).id)
        self.assertEqual(lead.stage.pipeline.organization, self.acme)

    def test_winning_a_lead_makes_a_customer(self):
        lead = self.create_lead()
        self.move(lead, stage_key='closed-won')
        customer = Customer.objects.get(email='ada@example.com')
        self.assertTrue(lead.is_converted)
        self.assertIsNotNone(lead.converted_at)
        self.assertEqual((customer.name, customer.status, customer.organization), ('Ada Lovelace', 'active', self.acme))

    def test_moving_back_deactivates_the_customer(self):
        lead = self.create_lead()
        self.move(lead, stage_key='closed-won')
        self.move(lead, stage_key='proposal')
        self.assertEqual(Customer.objects.get(email='ada@example.com').status, 'inactive')
        self.move(lead, stage_key='closed-won')
        self.assertEqual(Customer.objects.get(email='ada@example.com').status, 'active')

    def test_convert_to_customer(self):
        lead = self.create_lead()
        response = self.post(f'/api/leads/{lead.id}/convert/')
        self.assertEqual(response.status_code, 201)
        customer = Customer.objects.get(id=response.data['customer_id'])
        self.assertEqual((customer.name, customer.organization), ('Ada Lovelace', self.acme))

    def test_convert_to_deal(self):
        lead = self.create_lead()
        response = self.post(f'/api/leads/{lead.id}/convert_to_deal/', {'stage_key': 'proposal'})
        self.assertEqual(response.status_code, 201)
        deal = Deal.objects.get(lead=lead)
        self.assertEqual((deal.stage, deal.value, deal.is_won), (self.get_stage('Proposal'), 500, False))

        won = self.create_lead(email='won@example.com')
        response = self.post(f'/api/leads/{won.id}/convert_to_deal/', {'stage_key': 'closed-won'})
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Deal.objects.get(lead=won).is_won)
        self.assertTrue(Customer.objects.filter(email='won@example.com').exists())

    def test_converting_to_a_deal_needs_a_permission_for_deals(self):
        lead = self.create_lead()
        response = self.as_user(self.employee.user).post(
            f'/api/leads/{lead.id}/convert_to_deal/', {'stage_key': 'proposal'}, format='json'
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Deal.objects.exists())

    def test_filters_and_stats(self):
        self.create_lead(qualification_status='qualified', lead_score=80, source='website')
        self.create_lead(name='Grace Hopper', email='grace@example.com', lead_score=20, source='referral')
        self.create_lead(self.beta)

        def names(query):
            return [lead['name'] for lead in self.client.get(f'/api/leads/?{query}').data['results']]

        self.assertEqual(names('search=grace'), ['Grace Hopper'])
        self.assertEqual(names('qualification_status=qualified'), ['Ada Lovelace'])
        self.assertEqual(names('source=referral'), ['Grace Hopper'])

        stats = self.client.get('/api/leads/stats/').data
        self.assertEqual((stats['totalLeads'], stats['averageScore']), (2, 50))
        self.assertEqual(stats['statusCounts']['qualified'], 1)
        self.assertEqual(Lead.objects.count(), 3)


class DealTests(CrmTestCase):
    def setUp(self):
        super().setUp()
        self.client = self.as_user(self.owner)

    def create_deal(self, **fields):
        stage = self.get_stage('Lead')
        return Deal.objects.create(
            organization=self.acme, title='Deal', customer=self.customer,
            **{'stage': stage, 'pipeline': stage.pipeline, 'value': 100, **fields}
        )

    def test_create(self):
        deal = {'title': 'Big deal', 'customer': self.customer.id, 'value': 100}
        self.assertEqual(self.client.post('/api/deals/', deal, format='json').status_code, 201)
        self.assertEqual(Deal.objects.get().organization, self.acme)

        for user in (self.employee.user, self.buyer):
            self.assertEqual(self.as_user(user).post('/api/deals/', deal, format='json').status_code, 403)
        self.assertEqual(Deal.objects.count(), 1)

    def test_customer_of_another_organization(self):
        other = add_customer(self.beta, 'Other')
        response = self.client.post(
            '/api/deals/', {'title': 'Big deal', 'customer': other.id, 'value': 100}, format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_win_lose_and_reopen(self):
        deal = self.create_deal()

        def send(action, **data):
            response = self.client.post(f'/api/deals/{deal.id}/{action}/', data, format='json')
            self.assertEqual(response.status_code, 200)
            deal.refresh_from_db()
            return deal.is_won, deal.is_lost

        self.assertEqual(send('mark_won'), (True, False))
        self.assertIsNotNone(deal.actual_close_date)
        self.assertEqual(send('reopen'), (False, False))
        self.assertEqual(send('mark_lost', lost_reason='Price'), (False, True))
        self.assertEqual(deal.lost_reason, 'Price')

    def test_move(self):
        deal = self.create_deal()
        path = f'/api/deals/{deal.id}/move_stage/'
        self.client.post(path, {'stage_id': self.get_stage('Closed Won').id}, format='json')
        deal.refresh_from_db()
        self.assertTrue(deal.is_won)

        self.client.post(path, {'stage_id': self.get_stage('Proposal').id}, format='json')
        deal.refresh_from_db()
        self.assertFalse(deal.is_won)
        self.assertEqual(deal.stage, self.get_stage('Proposal'))

        foreign = {'stage_id': self.get_stage('Proposal', self.beta).id}
        self.assertEqual(self.client.post(path, foreign, format='json').status_code, 404)

    def test_stats(self):
        self.create_deal(value=300, is_won=True)
        self.create_deal(value=200)
        stats = self.client.get('/api/deals/stats/').data
        self.assertEqual((stats['total_deals'], stats['total_value'], stats['won'], stats['open']), (2, 500, 1, 1))
        self.assertEqual((stats['won_value'], stats['open_value']), (300, 200))
        self.assertEqual(stats['by_stage'], [{'stage_name': 'Lead', 'count': 2, 'total_value': 500}])


class CustomerTests(CrmTestCase):
    def test_search(self):
        add_customer(self.acme, 'Someone')
        results = self.as_user(self.owner).get('/api/customers/?search=buy').data['results']
        self.assertEqual([customer['name'] for customer in results], ['Buyer'])

    def test_status(self):
        for status, code in (('vip', 200), ('prospect', 200), ('nonsense', 400)):
            response = self.as_user(self.owner).patch(
                f'/api/customers/{self.customer.id}/', {'status': status}, format='json'
            )
            self.assertEqual(response.status_code, code)

    def test_notes(self):
        client = self.as_user(self.owner)
        path = f'/api/customers/{self.customer.id}'
        response = client.post(f'{path}/add_note/', {'note': 'Call back'}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual([note['note'] for note in client.get(f'{path}/notes/').data], ['Call back'])

    def test_wrong_filter(self):
        client = self.as_user(self.owner)
        self.assertEqual(client.get('/api/activities/?status=pending').status_code, 400)
        self.assertEqual(client.get('/api/activities/?status=scheduled').status_code, 200)
