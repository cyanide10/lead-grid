# Auth and permissions

## Signing in

`POST /api/auth/login/` with `username` (an email address works) and `password` returns:

| Field | Use |
|---|---|
| `access` | JWT, valid for 1 day. Send as `Authorization: Bearer <access>` |
| `refresh` | Valid for 7 days. Exchange at `POST /api/auth/token/refresh/` |
| `token` | Legacy token that doesn't expire. Send as `Authorization: Token <token>`. Used by Android |

The access token also carries the active profile, organization, roles and permissions, so the client can adjust its UI. Those claims go stale when roles or profiles change, so the backend checks the database instead of trusting them.

Refresh tokens are rotated, but old ones aren't blocked, so logging out doesn't invalidate a JWT.

## Profiles

A user has up to three profiles: `vendor`, `employee` and `customer`. The active one is chosen after login or in the profile switcher:

- `GET /api/auth/role-selection/available_roles/`
- `POST /api/auth/role-selection/select_role/`

New users get all three profiles with no organization. Creating an organization links their vendor profile to it. Being invited as an employee links their employee profile. A user must sign up before they can be invited.

## Who can do what

`RBACService.check_permission` decides in this order:

1. Superusers and staff users: allowed everywhere.
2. Active vendor profile for the organization: allowed.
3. Active employee profile **and** active `Employee` record: allowed if any of their active roles has the permission.
4. Everyone else: denied.

An employee with no role can read, but not change, the organization's records. They can still comment on issues, send messages and make calls.

| | Can see | Can change |
|---|---|---|
| Owner | Everything in their organization | Everything in it |
| Employee | Everything in their organization | What their roles allow |
| Customer | Their own customer record, issues, orders and payments, and the vendors they buy from | Their own issues: raise, edit, comment, delete |

Some details:

- Pipelines and their stages belong to `settings`, so changing them needs `settings:update`.
- Assigning roles with `user-roles/` needs `role:update`. Someone who may edit employees can also give them a role, but can't change their own.
- Only owners can manage memberships and the profiles of others. Nobody can make themselves an owner.
- Calls are only visible to the two people in them. Messages can't be changed or deleted.
- When an employee's status becomes `inactive` or `terminated`, their profile and membership are switched off. They come back when the status does.
- New records belong to the organization the user is working with, and can't be moved to another. They can only refer to records of the same one.
- A customer can belong to several organizations. Deleting them in one only removes the link to it.

`tests/test_access.py` checks these rules.

## Permissions

A permission is `resource:action`, for example `customer:update`. Resource names are **singular**, and actions are `read`, `create`, `update` and `delete`.

Creating an organization adds these permissions to it:

| Resources | Actions |
|---|---|
| `customer`, `activity`, `employee`, `order`, `payment`, `vendor`, `issue`, `role` | All four |
| `settings` | `read`, `update` |
| `analytics` | `read` |

> **`lead` and `deal` are missing from this list**, although the lead and deal endpoints check for them. Employees can therefore never create, edit or move leads and deals, whatever their role. See [Known issues](../known-issues.md).

Roles aren't created automatically. A vendor creates them under **Team**, then assigns them to employees.

## In the web app

| Tool | Use |
|---|---|
| `profiles` and `permission` in `AppRoutes.tsx` | Who can open a page (`ProtectedRoute` and `PermissionRoute`) |
| `PermissionContext` | `hasPermission(resource, action)` for showing or hiding buttons |
| `CRM_RESOURCES` in `utils/permissions.ts` | Resource name constants |

Hiding a button isn't access control. Every protected action needs a check in the backend too.

## Audit log

Signals in `crmApp/signals/audit_signals.py` record creates, updates and deletes for core models, with the changed fields. View them at `/api/audit-logs/`. The user comes from the request. Code that continues after one, such as the assistant while it streams an answer, makes its changes inside `with acting_as(user):` from `crmApp.middleware`.
