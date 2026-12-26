import hashlib
import hmac
import json
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APIClient

from crmApp.models import Issue, IssueComment

from .base import CrmTestCase, FakeResponse, add_customer, add_employee, create_user

LINEAR_ISSUE = {
    'id': 'linear-1',
    'identifier': 'ENG-1',
    'title': 'Broken chair',
    'description': 'It broke',
    'url': 'https://linear.app/x/issue/ENG-1',
    'priority': 2,
    'state': {'id': 'state-1', 'name': 'In Progress', 'type': 'started'},
    'team': {'id': 'team-1', 'name': 'Eng'},
    'createdAt': '2026-01-01T00:00:00Z',
    'updatedAt': '2026-01-01T00:00:00Z',
}


class IssueTests(CrmTestCase):
    def create_issue(self, **fields):
        return Issue.objects.create(**{
            'organization': self.acme, 'title': 'Broken chair', 'description': 'It broke', 'priority': 'high',
            'category': 'quality', 'raised_by_customer': self.customer, 'created_by': self.buyer, **fields
        })

    def test_customer_raises_an_issue(self):
        issue = {
            'organization': self.acme.id, 'title': 'Broken chair', 'description': 'It broke',
            'priority': 'high', 'category': 'quality'
        }
        for path in ('/api/issues/', '/api/client/issues/raise/', '/api/issues/raise/'):
            with self.subTest(path):
                response = self.as_user(self.buyer).post(path, issue, format='json')
                self.assertEqual(response.status_code, 201, response.data)
        for issue in Issue.objects.all():
            self.assertEqual((issue.raised_by_customer, issue.organization), (self.customer, self.acme))
        self.assertEqual(len(set(Issue.objects.values_list('issue_number', flat=True))), 3)

    def test_only_customers_raise_issues(self):
        issue = {'organization': self.acme.id, 'title': 'A', 'description': 'B', 'priority': 'high', 'category': 'other'}
        for user in (self.owner, self.employee.user):
            self.assertEqual(self.as_user(user).post('/api/issues/', issue, format='json').status_code, 403)
        self.assertFalse(Issue.objects.exists())

    def test_who_sees_an_issue(self):
        issue = self.create_issue()
        other_buyer = create_user('other')
        add_customer(self.acme, 'Other', other_buyer)
        for user, code in ((self.owner, 200), (self.employee.user, 200), (self.buyer, 200), (other_buyer, 404), (self.rival, 404)):
            with self.subTest(user.username):
                self.assertEqual(self.as_user(user).get(f'/api/issues/{issue.id}/').status_code, code)

    def test_resolve_and_reopen(self):
        issue = self.create_issue()
        agent = add_employee(create_user('agent'), self.acme, ['issue:update']).user
        # The second path is the one that the Android app uses
        for user, path in ((self.owner, f'/api/issues/{issue.id}/resolve/'), (agent, f'/api/issues/resolve/{issue.id}/')):
            with self.subTest(path):
                client = self.as_user(user)
                response = client.post(path, {'resolution_notes': f'By {user.username}'}, format='json')
                self.assertEqual(response.status_code, 200)
                issue.refresh_from_db()
                self.assertEqual(issue.status, 'resolved')
                self.assertIn(f'By {user.username}', issue.resolution_notes)
                self.assertEqual(issue.resolved_by.user if issue.resolved_by else None, user if user == agent else None)

                self.assertEqual(client.post(f'/api/issues/{issue.id}/reopen/').status_code, 200)
                issue.refresh_from_db()
                self.assertEqual(issue.status, 'open')

    def test_employee_without_permission(self):
        issue = self.create_issue()
        client = self.as_user(self.employee.user)
        self.assertEqual(client.post(f'/api/issues/{issue.id}/resolve/', {}, format='json').status_code, 403)
        self.assertEqual(client.patch(f'/api/issues/{issue.id}/', {'title': 'A'}, format='json').status_code, 403)

    def test_assign(self):
        issue = self.create_issue()
        response = self.as_user(self.owner).post(
            f'/api/issues/{issue.id}/assign/', {'employee_id': self.employee.id}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        issue.refresh_from_db()
        self.assertEqual(issue.assigned_to, self.employee)
        channels = [channel for channels, _ in self.get_pusher_events() for channel in channels]
        self.assertIn(f'private-user-{self.employee.user.id}', channels)

    def test_customer_comments(self):
        issue = self.create_issue()
        response = self.as_user(self.buyer).post(
            f'/api/client/issues/{issue.id}/comment/', {'comment': 'Any news?'}, format='json'
        )
        self.assertIn(response.status_code, (200, 201))
        comment = IssueComment.objects.get(issue=issue)
        self.assertEqual((comment.content, comment.author), ('Any news?', self.buyer))


@override_settings(LINEAR_API_KEY='linear-key')
class LinearTests(CrmTestCase):
    def test_own_comment_is_not_imported_again(self):
        issue = Issue.objects.create(
            organization=self.acme, title='Broken chair', description='It broke', created_by=self.owner,
            linear_issue_id='linear-1', linear_team_id='team-1', synced_to_linear=True
        )
        comments = []

        def linear(method, url, **options):
            body = options['json']
            if 'commentCreate' in body['query']:
                comments.append({
                    'id': 'comment-1', 'body': 'Hello', 'createdAt': '2026-01-01T00:00:00Z',
                    'user': {'id': 'bot', 'name': 'API key', 'email': 'bot@example.com'}
                })
            return FakeResponse({'data': {
                'issue': {**LINEAR_ISSUE, 'comments': {'nodes': comments}},
                'commentCreate': {'success': True, 'comment': comments[0] if comments else None},
            }})

        with patch('requests.sessions.Session.request', side_effect=linear):
            client = self.as_user(self.owner)
            response = client.post(f'/api/issues/{issue.id}/add_comment/', {'content': 'Hello'}, format='json')
            self.assertEqual(response.status_code, 201)
            self.assertEqual(len(comments), 1)
            client.get(f'/api/issues/{issue.id}/')
            client.get(f'/api/issues/{issue.id}/comments/')
        self.assertEqual([comment.author for comment in issue.comments.all()], [self.owner])

    def test_sync_command_for_one_organization(self):
        for organization in (self.acme, self.beta):
            organization.linear_team_id = 'team-1'
            organization.save()
            Issue.objects.create(
                organization=organization, title='Broken chair', description='It broke', created_by=self.owner
            )
        answer = FakeResponse({'data': {'issueCreate': {'success': True, 'issue': LINEAR_ISSUE}}})
        with patch('requests.sessions.Session.request', return_value=answer):
            call_command('sync_issues_to_linear', organization_id=self.acme.id, stdout=StringIO())
        self.assertTrue(self.acme.issues.get().synced_to_linear)
        self.assertFalse(self.beta.issues.get().synced_to_linear)

    def test_webhook_updates_every_copy(self):
        for organization in (self.acme, self.beta):
            Issue.objects.create(
                organization=organization, title='Old', description='Old', created_by=self.owner,
                linear_issue_id='linear-1', synced_to_linear=True
            )
        body = json.dumps({'type': 'Issue', 'action': 'update', 'data': LINEAR_ISSUE}).encode()
        response = APIClient().post(
            '/api/webhooks/linear/', body, content_type='application/json',
            HTTP_LINEAR_SIGNATURE=hmac.new(b'linear-secret', body, hashlib.sha256).hexdigest()
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(Issue.objects.values_list('title', 'status')), {('Broken chair', 'in_progress')}
        )

    def test_webhook_with_a_wrong_signature(self):
        issue = Issue.objects.create(
            organization=self.acme, title='Old', description='Old', created_by=self.owner, linear_issue_id='linear-1'
        )
        event = {'type': 'Issue', 'action': 'update', 'data': LINEAR_ISSUE}
        for secret, signature in (('linear-secret', 'wrong'), ('linear-secret', ''), ('', '')):
            with self.subTest(secret=secret, signature=signature), override_settings(LINEAR_WEBHOOK_SECRET=secret):
                response = APIClient().post(
                    '/api/webhooks/linear/', event, format='json', HTTP_LINEAR_SIGNATURE=signature
                )
                self.assertEqual(response.status_code, 401)
        issue.refresh_from_db()
        self.assertEqual(issue.title, 'Old')
