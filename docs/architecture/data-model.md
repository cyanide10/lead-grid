# Data model

The Django models in `shared-backend/crmApp/models/` are the only definition of the database. Migrations are generated locally and not committed.

```mermaid
erDiagram
    USER ||--o{ USER_PROFILE : has
    ORGANIZATION ||--o{ USER_PROFILE : "vendor or employee of"
    ORGANIZATION ||--o{ EMPLOYEE : employs
    ORGANIZATION ||--o{ ROLE : defines
    ROLE ||--o{ ROLE_PERMISSION : contains
    PERMISSION ||--o{ ROLE_PERMISSION : "granted by"
    ORGANIZATION ||--o{ CUSTOMER_ORGANIZATION : serves
    CUSTOMER ||--o{ CUSTOMER_ORGANIZATION : "client of"
    ORGANIZATION ||--o{ PIPELINE : has
    PIPELINE ||--o{ PIPELINE_STAGE : has
    PIPELINE_STAGE ||--o{ LEAD : holds
    PIPELINE_STAGE ||--o{ DEAL : holds
    CUSTOMER ||--o{ DEAL : has
    LEAD |o--o{ DEAL : "converted to"
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--o{ PAYMENT : "paid by"
    CUSTOMER ||--o{ ISSUE : raises
    ISSUE ||--o{ ISSUE_COMMENT : has
```

## Models by area

| Area | Models |
|---|---|
| Accounts | `User`, `UserProfile`, `RefreshToken`, `PasswordResetToken`, `EmailVerificationToken`, `PhoneVerification` |
| Tenancy | `Organization`, `UserOrganization` |
| Access control | `Role`, `Permission`, `RolePermission`, `UserRole` |
| People | `Employee`, `Vendor`, `Customer`, `CustomerOrganization` |
| Sales | `Lead`, `LeadStageHistory`, `Pipeline`, `PipelineStage`, `Deal` |
| Orders | `Order`, `OrderItem`, `Payment` |
| Support | `Issue`, `IssueComment` |
| Activity | `Activity`, `Call`, `AuditLog` |
| Messaging | `Message`, `Conversation`, `NotificationPreferences` |
| Calls | `JitsiCallSession`, `UserPresence` |
| AI and Telegram | `GeminiConversation`, `TelegramUser` |

Most models inherit `created_at` and `updated_at` from `TimestampedModel`. Shared fields such as `code`, `status`, address and contact details come from mixins in `models/base.py`.

## Things to know

- **A customer can have several vendors.** Use `CustomerOrganization`, which also holds each vendor's notes, credit limit and assigned employee. `Customer.organization` is the original single link and is still used in places.
- **Membership is stored in three places**: `UserProfile`, `UserOrganization` and, for staff, `Employee`. They have to agree. Permission checks read `UserProfile` and `Employee`.
- **Roles are stored in two places**: `Employee.role` is the main role, and `UserRole` holds extra ones. Permission checks combine both.
- **Custom user model.** `crmApp.User` signs in with `email`.

## Status values

| Field | Values |
|---|---|
| Issue status | `open`, `in_progress`, `resolved`, `closed` |
| Issue priority | `low`, `medium`, `high`, `urgent` |
| Issue category | `general`, `delivery`, `quality`, `billing`, `communication`, `technical`, `other` |
| Call status | `pending`, `ringing`, `active`, `completed`, `missed`, `rejected`, `cancelled` |
| Presence | `online`, `busy`, `away`, `offline` |

## Planned but never built

An earlier MySQL design (`database_schema.sql`, removed because it no longer matched the code) included tables that have no model today: `products`, `samples`, `payment_line_items`, `subscription_plans` and `subscriptions`. If you pick those up again, the file is in git history:

```powershell
git show 3b5600e:database_schema.sql
```
