"""
Activity feed

Everything that happened in an organization, newest first: its activities, plus
audit log entries (shown as notes) and video calls (shown as calls).
"""

from django.db.models import Q

from crmApp.models import Activity, AuditLog, JitsiCallSession
from crmApp.serializers import ActivityListSerializer
from crmApp.serializers.audit_log import AuditLogListSerializer
from crmApp.serializers.jitsi import JitsiCallSessionSerializer

# Call status -> activity status
CALL_STATUS = {
    'pending': 'scheduled',
    'ringing': 'scheduled',
    'active': 'in_progress',
    'completed': 'completed',
    'missed': 'cancelled',
    'rejected': 'cancelled',
    'cancelled': 'cancelled',
    'failed': 'cancelled',
}


def get_activity_feed(
    organization_id,
    activity_type=None,
    status=None,
    customer_id=None,
    lead_id=None,
    deal_id=None,
    assigned_to=None,
    search=None,
):
    """
    Return the feed as a list of dictionaries with the fields of ActivityListSerializer.

    customer_id, lead_id, deal_id and assigned_to only filter activities. Audit log
    entries and calls aren't linked to those, so they stay in the feed.
    """
    links = {
        'customer_id': customer_id,
        'lead_id': lead_id,
        'deal_id': deal_id,
        'assigned_to_id': assigned_to,
    }
    feed = _activities(organization_id, activity_type, status, search, links)
    if activity_type in (None, '', 'note'):
        feed += _audit_log_entries(organization_id, search)
    if activity_type in (None, '', 'call'):
        feed += _video_calls(organization_id, status, search)

    feed.sort(key=lambda entry: entry.get('created_at', ''), reverse=True)
    return feed


def _activities(organization_id, activity_type, status, search, links):
    activities = Activity.objects.filter(
        organization_id=organization_id,
        **{field: value for field, value in links.items() if value},
    )
    if activity_type:
        activities = activities.filter(activity_type=activity_type)
    if status:
        activities = activities.filter(status=status)
    if search:
        activities = activities.filter(
            Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(customer_name__icontains=search)
        )
    activities = activities.select_related('customer', 'lead', 'deal', 'assigned_to', 'created_by')
    return list(ActivityListSerializer(activities.order_by('-created_at'), many=True).data)


def _audit_log_entries(organization_id, search):
    logs = AuditLog.objects.filter(organization_id=organization_id)
    if search:
        logs = logs.filter(
            Q(description__icontains=search)
            | Q(resource_name__icontains=search)
            | Q(user_email__icontains=search)
        )
    logs = logs.select_related('user', 'related_customer', 'related_lead', 'related_deal').order_by('-created_at')

    return [
        {
            'id': f"audit-{log['id']}",  # Keeps it apart from the activity with the same ID
            'activity_type': 'note',
            'title': log.get('description') or f"{log.get('action_display', '')} {log.get('resource_type_display', '')}",
            'description': log.get('resource_name') or log.get('description', ''),
            'customer_name': log.get('user_email', 'System'),
            'status': 'completed',
            'created_at': log['created_at'],
            'updated_at': log.get('updated_at', log['created_at']),
            'scheduled_at': log['created_at'],
            'completed_at': log['created_at'],
            'organization': organization_id,
            'created_by': log.get('user'),
            'assigned_to': None,
        }
        for log in AuditLogListSerializer(logs, many=True).data
    ]


def _video_calls(organization_id, status, search):
    calls = JitsiCallSession.objects.filter(organization_id=organization_id)
    if status:
        calls = calls.filter(status__in=[call for call, activity in CALL_STATUS.items() if activity == status])
    if search:
        calls = calls.filter(Q(room_name__icontains=search) | Q(notes__icontains=search))
    calls = calls.select_related('initiator', 'recipient', 'organization').order_by('-created_at')

    return [_call_as_activity(call, organization_id) for call in JitsiCallSessionSerializer(calls, many=True).data]


def _call_as_activity(call, organization_id):
    call_type = call.get('call_type', 'audio')
    other_person = call.get('recipient_name') or call.get('initiator_name', 'Unknown')
    preposition = 'with' if call['status'] == 'completed' else 'to'

    description = call.get('notes')
    if not description:
        description = f"{call_type} call - {call['status']}"
        if call.get('duration_formatted'):
            description += f" ({call['duration_formatted']})"

    return {
        'id': call['id'],
        'activity_type': 'call',
        'title': f"{call_type.title()} Call {preposition} {other_person}",
        'description': description,
        'customer_name': other_person,
        'status': CALL_STATUS.get(call['status'], 'completed'),
        'created_at': call['created_at'],
        'updated_at': call.get('updated_at', call['created_at']),
        'scheduled_at': call.get('started_at') or call['created_at'],
        'completed_at': call.get('ended_at'),
        'organization': call.get('organization', organization_id),
        'created_by': call.get('initiator'),
        'assigned_to': call.get('recipient'),
    }
