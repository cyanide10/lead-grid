# Linear

Issues raised in the CRM can be copied to a [Linear](https://linear.app) team and kept in sync.

## Set up

1. In Linear, create an API key under **Settings → API**.
2. Set `LINEAR_API_KEY` in `shared-backend/.env`.
3. Find your team IDs:

   ```powershell
   python manage.py configure_linear --list-teams
   ```

4. Link each organization to a team:

   ```powershell
   python manage.py configure_linear --organization-name "My Org" --team-id "TEAM_ID"
   ```

5. To receive changes made in Linear, add a webhook there that points to `https://<backend>/api/webhooks/linear/`, and set its signing secret as `LINEAR_WEBHOOK_SECRET`. Without the secret, the backend refuses its events.

Give each organization its own team. Without one, issues go to `LINEAR_TEAM_ID`, whose default is a hard-coded ID from the original project. Set your own.

## What syncs

- **CRM to Linear:** new issues, and changes to title, description, priority and status. Comments are sent too.
- **Linear to CRM:** through the webhook, or on request with `sync_from_linear`.

| CRM status | Linear state |
|---|---|
| `open` | Todo, Backlog, Triage or similar |
| `in_progress` | In Progress, Started or similar |
| `resolved` | Done, Completed or similar |
| `closed` | Canceled or Closed |

| CRM priority | Linear priority |
|---|---|
| `urgent` | 1 |
| `high` | 2 |
| `medium` | 3 |
| `low` | 4 |

## Sync existing issues

```powershell
python manage.py sync_issues_to_linear
```

Add `--organization-id <id>` for one organization, or `--force` to send issues that are already synced again.

The API has the same actions: `POST /api/issues/{id}/sync_to_linear/`, `POST /api/issues/{id}/sync_from_linear/`, `POST /api/issues/bulk_sync_to_linear/` and `GET /api/issues/fetch_from_linear/`.

## Code

`services/linear_service.py` is the API client. `services/issue_linear_service.py` holds the sync logic, and `views/linear_webhook.py` receives changes and checks their signature.
