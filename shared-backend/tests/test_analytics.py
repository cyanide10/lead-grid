from datetime import timedelta

from django.utils import timezone

from crmApp.models import Deal

from .base import CrmTestCase, add_employee, create_user

PATHS = [
    'dashboard-stats', 'dashboard', 'quick_stats', 'sales_funnel',
    'revenue_by_period', 'employee_performance', 'top_performers',
]


class AnalyticsTests(CrmTestCase):
    def setUp(self):
        super().setUp()
        stage = self.get_stage('Proposal')
        for value, outcome in ((100, {'is_won': True}), (300, {'is_won': True}), (50, {'is_lost': True}), (70, {})):
            Deal.objects.create(
                organization=self.acme, title='Deal', customer=self.customer, stage=stage, pipeline=stage.pipeline,
                value=value, assigned_to=self.employee, actual_close_date=timezone.now().date() if outcome else None,
                **outcome
            )

    def get(self, path, user=None):
        return self.as_user(user or self.owner).get(f'/api/analytics/{path}')

    def test_who_may_see_them(self):
        newcomer = add_employee(create_user('newcomer'), self.acme).user
        for path in PATHS:
            for user, code in ((self.owner, 200), (self.employee.user, 200), (newcomer, 403), (self.buyer, 403)):
                with self.subTest(path=path, user=user.username):
                    self.assertEqual(self.get(f'{path}/', user).status_code, code)

    def test_dashboard(self):
        self.create_lead()
        stats = self.get('dashboard-stats/').data
        expected = {
            'total_leads': 1, 'total_deals': 4, 'total_customers': 1, 'total_revenue': 400,
            'active_deals_value': 70, 'won_deals_count': 2, 'lost_deals_count': 1, 'conversion_rate': 50,
        }
        self.assertEqual({key: stats[key] for key in expected}, expected)
        self.assertEqual(self.get('quick_stats/', self.rival).data['total_deals'], 0)

    def test_funnel_and_revenue(self):
        funnel = {stage['stage']: stage['count'] for stage in self.get('sales_funnel/').data['funnel_data']}
        self.assertEqual((funnel['Proposal'], funnel['Lead']), (4, 0))

        periods = self.get('revenue_by_period/?period=year').data['revenue_data']
        self.assertEqual([(period['revenue'], period['deals_count']) for period in periods], [(400, 2)])

        last_year = (timezone.now() - timedelta(days=400)).date()
        path = f'revenue_by_period/?start_date={last_year}&end_date={last_year + timedelta(days=1)}'
        self.assertEqual(self.get(path).data['revenue_data'], [])

    def test_employees(self):
        add_employee(create_user('newcomer'), self.acme)
        performers = self.get('top_performers/?metric=deals&limit=1').data['top_performers']
        self.assertEqual([(p['employee_id'], p['metric_value']) for p in performers], [(self.employee.id, 2)])
        self.assertEqual(len(self.get('employee_performance/').data['employee_performance']), 2)

    def test_wrong_parameters(self):
        for path in ('top_performers/?metric=x', 'top_performers/?limit=x', 'revenue_by_period/?period=x', 'dashboard/?start_date=x'):
            with self.subTest(path):
                self.assertEqual(self.get(path).status_code, 400)
