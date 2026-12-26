# Backend

Django 5.2 and Django REST Framework, with Channels and Daphne for WebSockets.

## Layout

```
shared-backend/
├── manage.py
├── start_server.py, start-server.bat   Start Daphne on port 8000
├── seed_database.py                    Alternative sample data (see Known issues)
├── telegram_poller.py                  Local Telegram bot without a public URL
├── setup_telegram_webhook.*            Register the Telegram webhook
├── mcp_server.py, mcp_tools/           MCP server and its tools
├── tests/                              Automated tests
├── crmAdmin/                           Settings, root URLs, ASGI/WSGI entry points
└── crmApp/
    ├── models/          Database models
    ├── serializers/     Validation and JSON output
    ├── viewsets/        API endpoints
    │   └── mixins/      Organization filtering, permission checks, shared filters and actions
    ├── views/           Endpoints that aren't viewsets (client issues, webhooks, Pusher auth)
    ├── services/        Business logic and integrations
    ├── consumers/       WebSocket consumer for call notifications
    ├── middleware/      Who is making a change, for the audit log
    ├── signals/         Audit logging
    ├── utils/           Profile and permission helpers, shared queries, Telegram formatting
    └── management/      manage.py commands
```

`crmApp/urls.py` is the full list of routes. See the [API reference](../api-reference.md).

## Conventions

- **Viewsets stay thin.** Put logic that more than one endpoint, assistant tool or bot command needs in `services/`.
- **Limit every query to the active organization.** Use `OrganizationFilterMixin`. It hides everything from customers unless you set `visible_to_customers`.
- **Check permissions on writes.** Add `ResourcePermissionMixin` and set `resource`, using a singular name such as `customer`. It checks every action that isn't a `GET`. `MemberResourceMixin` does the same for what all members of an organization can see, such as employees.
- **Get the active profile with `get_user_active_profile(user)`** from `utils/profile_context.py`. The middleware can't know it, because token authentication happens later.
- **Answer with the whole record** after creating or changing one: add `FullAnswerMixin` to the serializer. The Android app relies on it.
- **Only accept related records of the same organization:** add `SameOrganizationMixin` to the serializer, and use `RelatedIdField` for fields such as `assigned_to_id`.
- **Test who can't do it** in `tests/test_access.py`.
- Choose serializers per action with `ActionSerializerMixin` instead of writing `get_serializer_class`.
- Errors go through `crmApp.exceptions.custom_exception_handler`, and lists are paginated at 25 per page.

## Services

| Service | Purpose |
|---|---|
| `jwt_service` | Tokens and their claims |
| `rbac_service` | Permission checks, roles, default permissions |
| `sales_pipeline` | Stages, moving and closing leads and deals, converting leads to customers |
| `issue_tracking` | What happens when an issue changes: Linear and notifications |
| `employee_invitation` | Inviting employees |
| `activity_feed` | Activities, audit log and calls as one list |
| `message_service`, `pusher_service` | Messaging and real-time events |
| `gemini_service`, `gemini/` | AI assistant: the conversation, and its prompt and tools |
| `telegram_service`, `telegram_auth_service`, `telegram_rbac_service` | Telegram bot |
| `sms_service` | Twilio SMS |
| `linear_service`, `issue_linear_service` | Linear sync |
| `jitsi_service` | Calls and presence |

`auth_service`, `customer_service`, `lead_service`, `deal_service` and `mcp_proxy` aren't used; see [Known issues](../known-issues.md#code-to-remove).

## Management commands

Run with `python manage.py <command>`. Add `--help` for options.

| Command | Purpose |
|---|---|
| `seed_data` | Create sample data |
| `create_test_users`, `create_call_demo_users`, `create_issue_test_users`, `seed_jitsi_linear_data` | Create users or data for one feature |
| `seed_notification_preferences` | Create preferences for existing users |
| `ensure_all_profiles` | Give every user all three profiles |
| `ensure_role_permissions` | Give every role basic permissions |
| `add_employee` | Add a user to an organization as an employee |
| `show_org_employees`, `diagnose_employee_permissions` | Inspect staff and permissions |
| `configure_linear`, `setup_linear_teams`, `assign_linear_team_ids`, `sync_issues_to_linear` | Set up and run Linear sync |
| `clear_database` | **Deletes all data** |
| `fix_admin_user`, `update_permissions`, `remove_duplicate_permissions`, `remove_deals_leads_permissions`, `test_multivendor` | One-time repairs from earlier work. Read the code before running |

> `update_permissions` creates permission names the app no longer uses (such as `sales:view`), and `remove_deals_leads_permissions` removes ones it does need.

## Tests

```powershell
python manage.py test tests
```

They cover accounts, permissions, invitations, sales, orders, issues, messages, calls, analytics, the audit log, the assistant's tools and the Telegram bot, and take a few seconds. Nothing is sent over the network.

`tests/base.py` has the sample data: two organizations, each with an owner, and one of them with an employee and a customer. Start a test class from `CrmTestCase` and send requests with `self.as_user(self.owner)`.
