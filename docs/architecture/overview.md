# Overview

Too Good CRM (repository name `lead-grid`, Telegram bot name LeadGrid) is a multi-tenant CRM. Businesses manage customers, leads, deals, staff and support issues. Their customers get a separate portal.

```mermaid
flowchart LR
    Web["Web app<br/>React"] --> API
    Android["Android app<br/>Kotlin"] --> API
    TG["Telegram"] --> API
    API["Backend<br/>Django REST + Channels"] --> DB[("SQLite")]
    API --> Gemini["Gemini"]
    API --> Pusher["Pusher"]
    API --> Linear["Linear"]
    API --> Twilio["Twilio SMS"]
    Pusher --> Web
    Pusher --> Android
    Web --> Jitsi["Jitsi / 8x8"]
    Android --> Jitsi
```

| Folder | Contents |
|---|---|
| `shared-backend/` | Django 5.2 API, WebSocket consumer, MCP server |
| `web-frontend/` | React 19, TypeScript, Vite, Chakra UI v3 |
| `app-frontend/` | Android app in Kotlin and Jetpack Compose |
| `docs/` | This documentation |

## Main concepts

**Organization.** The tenant. Almost every business record belongs to one.

**Profile.** A user can act in three roles, each stored as a `UserProfile`. Exactly one is active (`is_primary`) at a time, and it decides which data the user sees.

| Profile | Who | Organization | Access |
|---|---|---|---|
| `vendor` | Business owner | The one they own | Everything in it |
| `employee` | Staff member | The one they work for | Whatever their roles allow |
| `customer` | Client | None directly; can be linked to several vendors | The client portal |

**Role and permission.** Permissions are `resource` + `action` pairs that belong to an organization. Roles group them, and employees get roles. See [Auth and permissions](auth-and-permissions.md).

**Sales pipeline.** Leads and deals both sit in stages of a pipeline. A lead can be converted to a customer or a deal. A new organization gets one pipeline with six stages: Lead, Qualified, Proposal, Negotiation, Closed Won and Closed Lost.

**Issue.** A support ticket. Only customers can raise one; vendors and employees work on it. It can sync to Linear.

## How a request works

1. The client sends `Authorization: Bearer <JWT>` (web) or `Authorization: Token <token>` (Android).
2. Django REST Framework authenticates the user.
3. The viewset looks up the active profile to find the organization, and limits the query to it.
4. Write actions check permissions through `RBACService`.
5. Services handle business logic and call integrations such as Linear or Pusher.
6. Changes to core records are written to the audit log.
