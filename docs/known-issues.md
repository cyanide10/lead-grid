# Known issues

What is broken or risky today, as a starting point for the rework. Checked on 2026-12-26 at commit `3b5600e`.

- **Tested** means it was reproduced by running the code.
- **Code** means it was found by reading the code and hasn't been reproduced.

Delete an entry when you fix it.

## Suggested order

1. Make the project installable and buildable: [1](#1-backend-dependencies-cant-be-installed), [2](#2-the-web-build-fails), [3](#3-migrations-arent-committed).
2. Close the [security gaps](#security). Do this first if the app is reachable from the internet.
3. Fix [permissions for leads and deals](#4-employees-cant-change-leads-or-deals), then the rest of the features.
4. Remove the [duplicate and unused code](#code-to-remove) before adding anything new.
5. Add tests as you go. There are none today.

## Setup and build

### 1. Backend dependencies can't be installed

**Tested.** `pip install -r requirements.txt` stops with a version conflict: `django-mcp==0.3.1` needs `mcp~=1.9.2`, but `mcp==1.22.0` is pinned. The app only uses `django-mcp` if it's installed, so removing that line fixes it.

The file is also saved as UTF-16, which some tools can't read, and it lists every indirect dependency. Save it as UTF-8 and keep only direct ones.

### 2. The web build fails

**Tested.** `npm run build` stops at `features/issues/pages/ClientIssuesPage.tsx`, line 9, because of a misplaced quote: `'../hooks'/useIssues'`.

Fixing the quote reveals 183 type errors in 78 files, so plan for a round of type fixes. `npx vite build` works because it skips type checking.

### 3. Migrations aren't committed

**Tested.** `shared-backend/.gitignore` ignores `migrations/`, so every developer generates their own and databases can't be upgraded safely. Remove that line, run `makemigrations crmApp`, and commit the result.

## Features

### 4. Employees can't change leads or deals

**Tested.** An employee whose role has every available permission still gets `403` when creating, editing or moving a lead or deal.

The endpoints check for `lead` and `deal` permissions, but `_create_default_permissions` in `serializers/organization.py` doesn't create them. Vendors aren't affected, because owners skip the check. The web app also opens the sales page based on the `order` permission instead.

Add `lead` and `deal` to the default permissions, add them to existing organizations, and guard `/sales` with them.

### 5. All analytics endpoints fail

**Tested.** Every `/api/analytics/` endpoint returns `500`. `viewsets/analytics.py` calls `RBACService(request.user).get_accessible_organizations()`, but the class takes no arguments and has no such method.

### 6. Links to missing pages

**Code.** Nine links in live pages go to `/deals`, which has no route, so users land on the "not found" page, for example after leaving a deal. They should go to `/sales`. They are in `DealDetailPage.tsx`, `EditDealPage.tsx`, `CustomerDetailPage.tsx` (all under `features/`) and `components/dashboard/WelcomeBanner.tsx`. Unused copies contain 47 more.

The client payments page is imported in `App.tsx` but has no route either.

### 7. Editing part of a lead fails

**Tested.** `PATCH /api/leads/{id}/` returns `400` unless `email` is included.

### 8. Saved AI conversations can't be opened

**Tested.** `GET /api/gemini/conversations/{id}/` returns `405`. Viewing and deleting are two actions on the same address, and only one is reachable. Combine them into one.

### 9. Sample data doesn't work as is

**Tested.**

- `seed_data` creates no user profiles, so lists are empty until you run `ensure_all_profiles --fix-orgs`. That in turn makes every user an owner, which hides permission bugs.
- `seed_database.py` creates no vendor profiles and uses plural permission names (`customers`), which nothing checks.

Replace both with one command that creates a vendor, an employee with a limited role, and a customer.

### 10. From the project's to-do list

These were in a personal note in the repository, without details:

- Check calls in the Android app
- Make the chat input responsive
- Sales pipeline

[Issue 4](#4-employees-cant-change-leads-or-deals) probably explains part of the pipeline item.

## Security

| Issue | Found by | Where |
|---|---|---|
| Pusher key and secret are committed. Replace them; they stay in git history | Code | `crmAdmin/settings.py` |
| `SECRET_KEY` is committed. It signs login tokens, so anyone with it can sign in as any user | Code | `crmAdmin/settings.py` |
| `DEBUG` is always on, which shows internal details in errors and allows any host | Code | `crmAdmin/settings.py` |
| The call WebSocket accepts connections without login, for any user ID | Tested | `consumers/video_call_consumer.py` |
| Anyone can change the Telegram webhook | Tested: no login needed | `viewsets/telegram.py` |
| The Telegram webhook doesn't check its secret, so messages can be faked | Code | `viewsets/telegram.py` |
| The Linear webhook accepts anything if no secret is set | Code | `views/linear_webhook.py` |
| Tokens are kept in `localStorage`, where injected scripts can read them | Code | `lib/apiClient.ts` |
| The Android app logs full requests, including passwords | Code | `data/api/ApiClient.kt` |
| Two legacy login tokens were committed in `test_call.py`, now deleted but still in git history. Revoke them if that database is still in use | Code | git history |

## Code to remove

None of this is used. It was kept so that the clean-up didn't change application code.

**Backend, in `shared-backend/crmApp/`**

- `mixins.py`, `validators.py`, `error_handler.py`, `permissions_helper.py`, `constants.py`, `decorators/`
- `utils.py`, which Python never loads because the `utils/` package has the same name
- `viewsets/base.py`, which imports a file that doesn't exist (`crmApp/permissions.py`)
- `services/mcp_proxy.py`
- The one-time commands listed under [Management commands](architecture/backend.md#management-commands)

**Web**

- 132 of 420 source files can't be reached from `main.tsx`. Most are duplicate pages in `pages/` and `features/`.
- `/debug/permissions` is available to all vendors and employees.

## Design problems worth solving

- **AI tools are written twice**, once for Gemini and once for MCP. See [AI assistant](integrations/ai-assistant.md#two-sets-of-tools).
- **Membership and roles are stored in several places** that can disagree. See [Data model](architecture/data-model.md#things-to-know).
- **The web and Android apps sign in differently.** Move Android to JWT and drop the legacy token, which never expires.
- **SQLite and the in-memory channel layer** limit the backend to one process. Production needs PostgreSQL and Redis.
- **The brand colour differs** between platforms. See [Design system](design/design-system.md).

## Ideas from the old roadmap

Not started: product catalogue linked to deals (the backend has no product model), tags, deal analytics screens, permission templates, more than one role per employee in the UI, and attachments in Android messages.
