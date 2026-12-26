import re

from asgiref.sync import async_to_sync
from django.test import TransactionTestCase

from crmApp.models import Customer, Deal, Employee, GeminiConversation, Issue, Lead, UserProfile
from crmApp.services.gemini.system_prompt import build_system_prompt
from crmApp.services.gemini.tools import create_tools
from crmApp.services.gemini.user_context import build_user_context

from .base import CrmTestCase, CrmTestMixin, add_customer, create_user, test_settings


@test_settings
class AssistantTests(CrmTestMixin, TransactionTestCase):
    """The tools use the database in another thread, so TestCase and its transaction don't work here."""

    def setUp(self):
        super().setUp()
        self.create_sample_data()

    def call(self, user, tool, **arguments):
        _, handlers = create_tools(build_user_context(user))
        return async_to_sync(handlers[tool])(**arguments)

    def test_tools_and_prompt_match(self):
        tools, handlers = create_tools(build_user_context(self.owner))
        names = [declaration.name for declaration in tools[0].function_declarations]
        self.assertEqual(sorted(names), sorted(handlers))
        self.assertEqual(len(names), len(set(names)))

        prompt = build_system_prompt(build_user_context(self.owner))
        mentioned = set(re.findall(r'\b(?:assign|create|delete|get|invite|list|mark|move|qualify|resolve|update)_[a-z_]+', prompt))
        self.assertEqual(mentioned - set(names), set())

    def test_leads(self):
        lead = self.call(self.owner, 'create_lead', name='Ada', email='ada@example.com')
        self.assertNotIn('error', lead)
        lead = Lead.objects.get(email='ada@example.com')
        self.assertEqual((lead.organization, lead.stage), (self.acme, self.get_stage('Lead')))

        self.assertNotIn('error', self.call(self.owner, 'qualify_lead', lead_id=lead.id))
        lead.refresh_from_db()
        self.assertEqual(lead.qualification_status, 'qualified')

    def test_deals(self):
        deal = self.call(self.owner, 'create_deal', title='Chairs', customer_id=self.customer.id, value=100)
        self.assertNotIn('error', deal)
        deal = Deal.objects.get()
        self.assertNotIn('error', self.call(self.owner, 'mark_deal_won', deal_id=deal.id))
        deal.refresh_from_db()
        self.assertTrue(deal.is_won)
        self.assertEqual(len(self.call(self.owner, 'list_deals')), 1)

    def test_permissions(self):
        lead = self.create_lead()
        deal = Deal.objects.create(organization=self.acme, title='Deal', value=1)
        issue = Issue.objects.create(organization=self.acme, title='Issue', description='-')
        for user, tool, arguments, allowed in (
            (self.employee.user, 'update_lead', {'lead_id': lead.id, 'name': 'New'}, True),
            (self.employee.user, 'delete_customer', {'customer_id': self.customer.id}, False),
            (self.buyer, 'delete_customer', {'customer_id': self.customer.id}, False),
            (self.buyer, 'list_leads', {}, False),
            (self.employee.user, 'update_deal', {'deal_id': deal.id, 'title': 'New'}, False),
            (self.employee.user, 'resolve_issue', {'issue_id': issue.id}, False),
            (self.employee.user, 'move_lead_stage', {'lead_id': lead.id, 'stage': 'Qualified'}, True),
            (self.buyer, 'move_lead_stage', {'lead_id': lead.id, 'stage': 'Proposal'}, False),
            (self.buyer, 'get_lead', {'lead_id': lead.id}, False),
            (self.buyer, 'get_dashboard_stats', {}, False),
            (self.buyer, 'get_deal_stats', {}, False),
            (self.buyer, 'list_employees', {}, False),
            (self.buyer, 'list_roles', {}, False),
            (self.owner, 'delete_customer', {'customer_id': self.customer.id}, True),
        ):
            with self.subTest(user=user.username, tool=tool):
                self.assertEqual('error' not in str(self.call(user, tool, **arguments)), allowed)
        lead.refresh_from_db()
        self.assertEqual(lead.name, 'New')

    def test_other_organizations(self):
        foreign = add_customer(self.beta, 'Foreign')
        self.assertIn('error', self.call(self.owner, 'delete_customer', customer_id=foreign.id))
        self.assertTrue(Customer.objects.filter(id=foreign.id).exists())
        self.assertNotIn('Foreign', str(self.call(self.owner, 'list_customers')))

    def test_customers_only_see_themselves(self):
        other = add_customer(self.acme, 'Other')
        Issue.objects.create(organization=self.acme, title='Theirs', description='-', raised_by_customer=other)
        UserProfile.objects.filter(user=self.buyer).update(organization=self.acme)
        self.assertEqual([customer['name'] for customer in self.call(self.buyer, 'list_customers')], ['Buyer'])
        self.assertIn('error', self.call(self.buyer, 'get_customer', customer_id=other.id))
        self.assertEqual(self.call(self.buyer, 'list_issues'), [])

        # Nor can they raise issues in the name of others
        issue = self.call(
            self.buyer, 'create_issue', title='Mine', description='-', organization_id=self.acme.id, customer_id=other.id
        )
        self.assertEqual(Issue.objects.get(id=issue['id']).raised_by_customer, self.customer)

    def test_without_active_profile(self):
        UserProfile.objects.filter(user=self.employee.user).update(status='inactive')
        with self.assertRaises(ValueError):
            build_user_context(self.employee.user)

    def test_invite_employee(self):
        user = create_user('colleague')
        result = self.call(self.owner, 'invite_employee', email=user.email, first_name='New', last_name='Colleague')
        self.assertNotIn('error', result)
        self.assertEqual(Employee.objects.get(user=user).user_profile.organization, self.acme)


class SavedConversationTests(CrmTestCase):
    def test_read_and_delete(self):
        conversation = GeminiConversation.objects.create(conversation_id='abc', user=self.owner, messages=[])
        conversation.add_message('user', 'Hello')
        path = '/api/gemini/conversations/abc/'

        for method in ('get', 'delete'):
            self.assertEqual(getattr(self.as_user(self.rival), method)(path).status_code, 404)
        messages = self.as_user(self.owner).get(path).data['messages']
        self.assertEqual([(message['role'], message['content']) for message in messages], [('user', 'Hello')])

        self.assertEqual(self.as_user(self.owner).delete(path).status_code, 200)
        self.assertFalse(GeminiConversation.objects.exists())
