# Too Good CRM

A multi-tenant CRM for managing customers, leads, deals, staff and support issues, with a separate portal for customers.

| Folder | What it is |
|---|---|
| [`shared-backend/`](shared-backend/README.md) | Django REST API |
| [`web-frontend/`](web-frontend/README.md) | React web app |
| [`app-frontend/`](app-frontend/README.md) | Android app |
| [`docs/`](docs/README.md) | Documentation |

> **Status:** due for a rework. Several features aren't finished, and some secrets must be replaced before it goes online. See [Known issues](docs/known-issues.md).

## Features

- Customers, leads, deals and a drag-and-drop sales pipeline
- Orders, payments and activity tracking
- Support issues raised by customers, with [Linear](docs/integrations/linear.md) sync
- Vendor, employee and customer profiles, with role-based permissions
- Messaging and [video calls](docs/integrations/video-calls.md)
- [AI assistant](docs/integrations/ai-assistant.md) on web, Android and [Telegram](docs/integrations/telegram.md)

## Get started

Follow [Setup](docs/getting-started/setup.md) to run everything locally. No API keys are needed for the core CRM.

After setup, start the backend from `shared-backend/`:

```powershell
python start_server.py
```

Then start the web app from `web-frontend/`:

```powershell
npm run dev
```

Open <http://localhost:5173>.

## Documentation

- [Overview](docs/architecture/overview.md): how the parts fit together
- [API reference](docs/api-reference.md): all endpoints
- [Configuration](docs/getting-started/configuration.md): environment variables
- [All documentation](docs/README.md)
