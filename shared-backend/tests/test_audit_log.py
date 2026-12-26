from crmApp.middleware import acting_as
from crmApp.models import AuditLog, Deal

from .base import CrmTestCase


class AuditLogTests(CrmTestCase):
    def test_who_changed_what(self):
        """Not the owner of the organization, but the one who sent the request."""
        lead = self.create_lead()
        self.as_user(self.employee.user).patch(f'/api/leads/{lead.id}/', {'name': 'New'}, format='json')
        entry = AuditLog.objects.filter(resource_type='lead', action='update').latest('id')
        self.assertEqual((entry.user, entry.resource_id, entry.organization), (self.employee.user, lead.id, self.acme))
        self.assertEqual(entry.user_profile_type, 'employee')

    def test_changes_outside_of_requests(self):
        with acting_as(self.owner):
            lead = self.create_lead()
        self.assertEqual(AuditLog.objects.get(resource_type='lead', resource_id=lead.id).user, self.owner)

    def test_moving_a_deal(self):
        stage = self.get_stage('Lead')
        deal = Deal.objects.create(
            organization=self.acme, title='Chairs', customer=self.customer, value=100, stage=stage, pipeline=stage.pipeline
        )
        self.as_user(self.owner).post(
            f'/api/deals/{deal.id}/move_stage/', {'stage_id': self.get_stage('Proposal').id}, format='json'
        )
        entry = AuditLog.objects.get(resource_type='deal', action='moved')
        self.assertEqual((entry.user, entry.changes), (self.owner, {'stage': {'old': 'Lead', 'new': 'Proposal'}}))

    def test_other_organizations_do_not_see_it(self):
        with acting_as(self.owner):
            self.create_lead()
        for user, count in ((self.owner, 1), (self.rival, 0)):
            entries = self.as_user(user).get('/api/audit-logs/?resource_type=lead').data
            self.assertEqual(entries['count'], count)
