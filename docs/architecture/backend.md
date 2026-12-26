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
├── crmAdmin/                           Settings, root URLs, ASGI/WSGI entry points
└── crmApp/
    ├── models/          Database models
    ├── serializers/     Validation and JSON output
    ├── viewsets/        API endpoints
    │   └── mixins/      Organization filtering, permission checks, audit, Linear sync
    ├── views/           Endpoints that aren't viewsets (client issues, webhooks, Pusher auth)
    ├── services/        Business logic and integrations
    ├── consumers/       WebSocket consumer for call notifications
    ├── middleware/      Organization context
    ├── signals/         Audit logging
    ├── utils/           Profile and permission helpers, Telegram formatting
    └── management/      manage.py commands
```

`crmApp/urls.py` is the full list of routes. See the [API reference](../api-reference.md).

## Conventions

- **Viewsets stay thin.** Put logic that more than one endpoint needs in `services/`.
- **Limit every query to the active organization.** Use `OrganizationFilterMixin`.
- **Check permissions on writes** with `PermissionCheckMixin.check_permission(request, resource, action)`, using singular resource names such as `customer`.
- **Read the profile from the database, not from the middleware.** `OrganizationContextMiddleware` runs before token authentication, so for token requests `request.user.active_profile` isn't set. `PermissionCheckMixin` handles this.
- Errors go through `crmApp.exceptions.custom_exception_handler`, and lists are paginated at 25 per page.

## Services

| Service | Purpose |
|---|---|
| `auth_service`, `jwt_service` | Registration, login, token claims |
| `rbac_service` | Permission checks, roles |
| `customer_service`, `lead_service`, `deal_service` | CRM logic, including lead conversion |
| `message_service`, `pusher_service` | Messaging and real-time events |
| `gemini_service`, `mcp_proxy` | AI assistant (`mcp_proxy` is unused) |
| `telegram_service`, `telegram_auth_service`, `telegram_rbac_service` | Telegram bot |
| `sms_service` | Twilio SMS |
| `linear_service`, `issue_linear_service` | Linear sync |
| `jitsi_service` | Calls and presence |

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

There are none: `crmApp/tests.py` is empty. The old root-level `test_*.py` files were manual scripts tied to specific users in one developer's database, and have been removed.
