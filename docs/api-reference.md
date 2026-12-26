# API reference

Base address in development: `http://localhost:8000/api/`. Paths end with a slash.

Endpoints need a token unless marked **public**. See [Auth and permissions](architecture/auth-and-permissions.md). Data is limited to the active profile's organization.

Routes are defined in `shared-backend/crmApp/urls.py`. While the server is running, you can also browse the API at `/api/`.

## Conventions

- Lists return `count`, `next`, `previous` and `results`, 25 per page (`?page=2`).
- Most lists accept `?search=` and `?ordering=`.
- Errors return `error`, `details` and `status_code`.
- Where a resource is listed as **CRUD**, it supports `GET` and `POST` on the list, and `GET`, `PUT`, `PATCH` and `DELETE` on `/{id}/`.

## Accounts

| Endpoint | Purpose |
|---|---|
| `POST auth/login/` | Sign in. **Public** |
| `POST users/` | Register. **Public** |
| `POST auth/token/refresh/`, `auth/token/verify/` | Refresh or check a JWT. **Public** |
| `POST auth/logout/` | Sign out |
| `POST auth/change-password/` | Change password |
| `GET users/me/`, `PATCH users/update_profile/` | Own account |
| `GET auth/role-selection/available_roles/`, `current_role/` | Profiles to choose from, and the active one |
| `POST auth/role-selection/select_role/` | Change the active profile |
| `user-profiles/` | Profiles; actions `activate`, `deactivate`, `suspend`, `my_profiles` |
| `GET user-context/permissions/?organization=<id>` | Own permissions |
| `POST user-context/check_permission/` | Check one permission |

## Organizations and staff

| Endpoint | Purpose |
|---|---|
| `organizations/` | CRUD; actions `my_organizations`, `all_organizations`, `{id}/members`, `{id}/add_member` |
| `user-organizations/` | Memberships |
| `employees/` | CRUD; actions `invite`, `departments`, `{id}/terminate`, `{id}/issues`, `{id}/assigned_issues` |
| `employee-invitations/` | Actions `invite_employee`, `remove_employee`, `list_employees` |
| `roles/` | CRUD; actions `{id}/permissions`, `{id}/update_permissions`, `{id}/assign_permission`, `{id}/remove_permission`, `{id}/users` |
| `permissions/` | Permissions; actions `by_resource`, `available_resources`, `available_actions` |
| `user-roles/` | Role assignments; actions `bulk_assign`, `bulk_remove`, `by_role`, `by_user`, `my_roles`, `user_permissions` |

## CRM

| Endpoint | Purpose |
|---|---|
| `customers/` | CRUD; actions `stats`, `{id}/activate`, `{id}/deactivate`, `{id}/notes`, `{id}/add_note`, `{id}/activities`, `{id}/vendors`, `{id}/add_vendor`, `{id}/remove_vendor` |
| `leads/` | CRUD; actions `stats`, `{id}/qualify`, `{id}/disqualify`, `{id}/assign`, `{id}/update_score`, `{id}/move_stage`, `{id}/convert`, `{id}/convert_to_deal`, `{id}/activities`, `{id}/add_activity` |
| `deals/` | CRUD; actions `stats`, `{id}/move_stage`, `{id}/mark_won`, `{id}/mark_lost`, `{id}/reopen` |
| `pipelines/` | CRUD; actions `{id}/set_default`, `{id}/reorder_stages` |
| `pipeline-stages/` | CRUD; action `{id}/reorder` |
| `vendors/` | CRUD; actions `types`, `stats`, `{id}/issues` |
| `orders/` | CRUD; actions `stats`, `{id}/complete`, `{id}/cancel` |
| `payments/` | CRUD; actions `stats`, `{id}/process`, `{id}/mark_failed` |
| `activities/` | CRUD; actions `stats`, `upcoming`, `overdue`, `{id}/complete`, `{id}/cancel` |
| `audit-logs/` | Read-only; actions `stats`, `recent`, `timeline` |
| `analytics/` | `dashboard`, `dashboard-stats`, `quick_stats`, `sales_funnel`, `revenue_by_period`, `employee_performance`, `top_performers`. **All currently fail** |

`move_stage` takes `{"stage_id": <id>}`.

## Issues

| Endpoint | Purpose |
|---|---|
| `issues/` | Vendor and employee side; actions `stats`, `{id}/assign`, `{id}/resolve`, `{id}/reopen`, `{id}/comments`, `{id}/add_comment` and the [Linear](integrations/linear.md) actions |
| `POST issues/raise/`, `issues/resolve/{id}/` | Raise or resolve an issue |
| `GET client/issues/`, `client/issues/{id}/` | Customer's own issues |
| `POST client/issues/raise/` | Raise an issue as a customer |
| `POST client/issues/{id}/comment/` | Comment as a customer |

## Messages and notifications

| Endpoint | Purpose |
|---|---|
| `messages/` | Messages, read-only; actions `send`, `{id}/mark_read`, `unread_count`, `recipients`, `with_user` |
| `conversations/` | Conversations |
| `notification-preferences/me/` | Own preferences |
| `POST pusher/auth/` | Authorize a Pusher channel |

## Integrations

| Endpoint | Documented in |
|---|---|
| `gemini/` | [AI assistant](integrations/ai-assistant.md) |
| `jitsi-calls/`, `user-presence/` | [Video calls](integrations/video-calls.md) |
| `telegram/` | [Telegram bot](integrations/telegram.md) |
| `POST webhooks/linear/` (**public**, signed) | [Linear](integrations/linear.md) |

## WebSocket

`ws://localhost:8000/ws/video-call/<user_id>/` delivers call events. Browsers can't send a header with it, so pass the token as a subprotocol: `new WebSocket(url, ['bearer', token])`. Users can only connect with their own ID.

## Other paths

- `/admin/`: Django admin.
- `/media/`: uploaded files, in development only.
