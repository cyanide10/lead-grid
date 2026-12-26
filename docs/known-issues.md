# Known issues

What is broken or risky today, as a starting point for the rework. Checked on 2026-12-27, after the refactoring that followed commit `7f8780e`.

- **Tested** means it was reproduced by running the code.
- **Code** means it was found by reading the code and hasn't been reproduced.

Delete an entry when you fix it.

## Suggested order

1. Replace the [committed secrets](#secrets-and-tokens) and turn off `DEBUG`. Do this before the app is reachable from the internet.
2. [Commit the migrations](#1-migrations-arent-committed).
3. Fix [permissions for leads and deals](#2-employees-cant-change-leads-or-deals).
4. Replace the [invented data](#4-pages-with-invented-data) while reworking those screens.
5. Remove the [duplicate and unused code](#code-to-remove) before adding anything new.

## Setup and features

### 1. Migrations aren't committed

**Tested.** `shared-backend/.gitignore` ignores `migrations/`, so every developer generates their own and databases can't be upgraded safely. Remove that line, run `makemigrations crmApp`, and commit the result.

### 2. Employees can't change leads or deals

**Tested.** An employee whose role has every available permission still gets `403` when creating, editing or moving a lead or deal.

The endpoints check for `lead` and `deal` permissions, but the default permissions in `services/rbac_service.py` don't include them. Vendors aren't affected, because owners skip the check. The web app also opens the sales page based on the `order` permission instead.

Add `lead` and `deal` to the default permissions, add them to existing organizations, and guard `/sales` with them.

### 3. Sample data doesn't work as is

**Tested.**

- `seed_data` creates no user profiles, so lists are empty until you run `ensure_all_profiles --fix-orgs`. That in turn makes every user an owner, which hides permission bugs.
- `seed_database.py` creates no vendor profiles and uses plural permission names (`customers`), which nothing checks.

Replace both with one command that creates a vendor, an employee with a limited role, and a customer. `tests/base.py` shows how.

### 4. Pages with invented data

**Code.** These look finished but don't show real data:

| Where | What is invented |
|---|---|
| Web `/client/dashboard` | All numbers, vendors and orders |
| Web `/client/orders/:id` | The same sample order for every ID |
| Web `/client/vendors` | Categories, order counts and ratings |
| Web `/employee/dashboard`, `/employee/tasks` | The task lists |
| Web dashboards | Trends such as "+12%" |
| Android `MyOrdersScreen` | All orders |

### 5. Smaller problems

**Sales**

- Moving a deal to "Closed Lost" doesn't mark it as lost, and marking it as won or lost doesn't move it to another stage. (Tested)
- A lead stays "converted" after it leaves "Closed Won". Changing its stage with `PATCH` instead of `move_stage` doesn't convert it at all. (Tested)
- `move_stage` puts a lead in the first stage if the requested one doesn't exist. (Tested)
- `reorder_stages` returns `500`. (Tested)
- The web and Android sales boards have five fixed columns. Leads and deals in other stages, and lost ones, aren't shown. (Code)
- The sales page counts a won lead and the deal made from it both as revenue. (Code)
- `GET /api/leads/{id}/activities/` is always empty. (Tested)
- Converting a lead without an email address gives the customer a made-up one, `name@example.com`. (Code)

**Other API problems**

- `sync_to_linear` returns `500` without a Linear key. (Tested)
- A call that has already ended can still be rejected. (Tested)
- Reopening a deal sets its status to `active`, but moving it out of "Closed Won" sets it to `open`. (Code)
- Employees invited through the assistant or MCP get a random password that nobody sees. (Code)
- The default password rules accept `123456`. The stricter ones are commented out in `crmAdmin/settings.py`. (Tested)

**Web**

- The phone verification page needs `window.Telegram.WebApp`, which is only there inside Telegram. (Code)
- A new conversation shows "Unknown User" until the first message is sent. (Code)
- Editing a customer requires a last name. So does the Android app. (Code)

**Android**

- "Next action" of a deal and the email and Telegram fields of an activity can be filled in, but the server has no such fields, so they are lost. (Code)
- Every screen creates its view model with `remember { ... }` instead of `viewModel()`, so requests keep running after leaving it, and rotating the device loads everything again. (Code)

### 6. From the project's to-do list

These were in a personal note in the repository, without details:

- Check calls in the Android app
- Make the chat input responsive
- Sales pipeline

## Security

### Who can see and do what

The API now checks who may change what: see [Auth and permissions](architecture/auth-and-permissions.md#who-can-do-what). These points are left, because they depend on how the product should work:

- **Employees can read everything** in their organization, even without a role. Only changes need a permission. (Tested)
- **Customers are shared by email address.** When an organization enters a customer whose email address is known, it is linked to that customer. It then sees and can edit the same record, including the notes, credit limit and payment terms of the other organizations. (Tested)
- **Employees who may edit or invite others can give them any role**, even one that allows more than their own. (Tested)
- Every user can call every other one by ID or email address, whatever their organization. (Tested)
- Employees who left before 2026-12-27 can still read their old organization's data, until their record is saved again. This saves them all (Code):

  ```powershell
  python manage.py shell -c "from crmApp.models import Employee; [e.save() for e in Employee.objects.filter(status__in=Employee.LEFT_STATUSES)]"
  ```

### Secrets and tokens

| Issue | Found by | Where |
|---|---|---|
| Pusher key and secret are committed. Replace them; they stay in git history | Code | `crmAdmin/settings.py` |
| `SECRET_KEY` is committed. It signs login tokens, so anyone with it can sign in as any user | Code | `crmAdmin/settings.py` |
| `DEBUG` is always on, which shows internal details in errors and allows any host | Code | `crmAdmin/settings.py` |
| `send-verification-code` returns the code in its answer, so it doesn't prove who owns the phone number | Tested | `viewsets/phone_verification.py` |
| Old server logs contain passwords in plain text: until this refactoring, every login was logged. Delete them | Code | Log files |
| Tokens are kept in `localStorage`, where injected scripts can read them | Code | `lib/session.ts` |
| Two legacy login tokens were committed in `test_call.py`, now deleted but still in git history. Revoke them if that database is still in use | Code | git history |

## Code to remove

None of this is used. The refactoring didn't touch it, apart from small changes that keep it compiling.

**Backend, in `shared-backend/crmApp/`**

- `mixins.py`, `validators.py`, `error_handler.py`, `permissions_helper.py`, `constants.py`, `tests.py`, `decorators/`, `utils/decorators.py`
- `utils.py`, which Python never loads because the `utils/` package has the same name
- `viewsets/base.py`, which imports a file that doesn't exist (`crmApp/permissions.py`)
- `viewsets/mixins/audit_mixin.py`, `viewsets/mixins/linear_sync_mixin.py`
- `services/mcp_proxy.py`, `customer_service.py`, `lead_service.py`, `deal_service.py`, `auth_service.py`
- `serializers/call.py`
- The one-time commands listed under [Management commands](architecture/backend.md#management-commands)

**Web, in `web-frontend/src/`**

137 of 431 source files can't be reached from `main.tsx`. Most are copies of pages and components that exist elsewhere. These have code that exists nowhere else, so look at them first:

- `services/mockData.ts`, `utils/testCRUD.ts`, `config/index.ts`
- `theme/tokens.ts`, `semanticTokens.ts`, `utils.ts`, `index.ts`
- `components/`: `profile/ProfileSwitcher.tsx`, `organization/OrganizationSwitcher.tsx`, `dashboard/PermissionSidebar.tsx`, `common/BulkActions.tsx`, `ui/color-mode.tsx`, `ui/radio.tsx`
- `features/messages/components/`: `SimpleVoiceChat.tsx`, `GeminiChatWindow.tsx`
- `hooks/usePusherVideoCall.ts`, `hooks/usePermissions.ts`
- The sales, leads and deals pages for employees in `pages/employee/` and `features/employees/`, and `pages/vendor/SalesPage.tsx`

Some service functions that no page uses call addresses the backend doesn't have: `close` in `issue.service.ts`, order items in `order.service.ts`, `confirm`, `refund` and `markFailed` in `payment.service.ts`, and `reorderStages`, `bulkUpdate` and `exportDeals` in `deal.service.ts`.

`/debug/permissions` is available to all vendors and employees.

**Android, in `app/src/main/java/too/good/crm/`**

26 of 160 source files aren't used:

- `UserSession.kt`, `ui/components/PrimaryButton.kt`, `ui/components/SecondaryButton.kt`: only a comment that the code has moved
- `features/`: `activities/Activity.kt`, `client/issues/Issue.kt`, `client/issues/IssuesScreen.kt`, `dashboard/ResponsiveDashboardScreen.kt`, `deals/CreateDealDialog.kt`, `deals/Deal.kt`, `employees/InviteEmployeeDialog.kt`, `issues/CreateIssueDialog.kt`, `leads/CreateLeadDialog.kt`, `messaging/viewmodel/MessagingViewModel.kt`, `sales/SalesScreen.kt`, `sales/SalesViewModel.kt`, `settings/SettingsScreenNew.kt`
- `ui/components/`: `AppTopBar.kt`, `DialogComponents.kt`, `ErrorComponents.kt`, `LoadingComponents.kt`, `RoleSwitcher.kt`, `StyledTextField.kt`
- `ui/navigation/Navigation.kt`, `ui/theme/Shape.kt`, `ui/theme/Theme.kt`, `ui/theme/Type.kt`

## Design problems worth solving

- **AI tools are written twice**, once for Gemini and once for MCP. See [AI assistant](integrations/ai-assistant.md#two-sets-of-tools).
- **Membership and roles are stored in several places** that can disagree. See [Data model](architecture/data-model.md#things-to-know).
- **The web and Android apps sign in differently.** Move Android to JWT and drop the legacy token, which never expires.
- **SQLite and the in-memory channel layer** limit the backend to one process. Production needs PostgreSQL and Redis.
- **The brand colour differs** between platforms. See [Design system](design/design-system.md).

## Ideas from the old roadmap

Not started: product catalogue linked to deals (the backend has no product model), tags, deal analytics screens, permission templates, more than one role per employee in the UI, and attachments in Android messages.
