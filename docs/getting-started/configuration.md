# Configuration

## Backend

Settings are read from `shared-backend/.env`, which is ignored by git. All of these are optional for running the core CRM. `.env.example` currently lists only the video variables; this table is complete.

| Variable | Default | Purpose |
|---|---|---|
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hosts. Only used when `DEBUG` is off |
| `CORS_EXTRA_ORIGINS` | empty | Extra allowed web origins, comma-separated |
| `GEMINI_API_KEY` | empty | AI assistant (web, Android and Telegram) |
| `TG_BOT_TOKEN` | empty | Telegram bot token from BotFather |
| `TG_WEBHOOK_SECRET` | empty | Sent to Telegram by the setup script; the backend doesn't check it yet |
| `BACKEND_URL` | `http://localhost:8000` | Public address, read only by `setup_telegram_webhook.py` |
| `PUSHER_APP_ID`, `PUSHER_KEY`, `PUSHER_SECRET` | hard-coded | Real-time events. Set your own; see the warning below |
| `PUSHER_CLUSTER` | `ap2` | Pusher region |
| `JITSI_8X8_APP_ID` | empty | 8x8 app ID. If this or the key is empty, calls use the public `meet.jit.si` server |
| `JITSI_8X8_API_KEY` | empty | 8x8 RSA **private key**, including the BEGIN and END lines |
| `JITSI_8X8_KID` | empty | 8x8 key ID |
| `JITSI_SERVER` | `8x8.vc` | 8x8 server domain |
| `JITSI_USE_PUBLIC_SERVER` | `false` | `true` forces `meet.jit.si` |
| `LINEAR_API_KEY` | empty | Linear issue sync |
| `LINEAR_WEBHOOK_SECRET` | empty | Verifies Linear webhooks. If empty, verification is skipped |
| `LINEAR_TEAM_ID` | hard-coded ID | Fallback Linear team. Set your own |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` | empty | SMS codes for phone verification. If missing, messages are only logged |
| `MCP_SERVER_TITLE`, `MCP_SERVER_INSTRUCTIONS`, `MCP_SERVER_VERSION` | set | Read into settings |

`TG_BOT_USERNAME` (default `LeadGrid_bot`) is looked up in Django settings, not in the environment. To change it, add it to `crmAdmin/settings.py`.

> **Rotate the Pusher credentials.** A working-looking key and secret are committed as defaults in `crmAdmin/settings.py`, and they remain in git history. Create new ones in Pusher and supply them through the environment.

These values are fixed in `crmAdmin/settings.py` and must be changed before any deployment:

- `SECRET_KEY` is hard-coded. It also signs login tokens.
- `DEBUG` is always `True`, which allows every host.
- The database is SQLite (`shared-backend/db.sqlite3`). `DATABASE_URL` is not supported.
- WebSocket messages use an in-memory channel layer, which only works with one server process.

## Web app

Optional file: `web-frontend/.env`.

| Variable | Default | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | empty | Backend address **without** `/api`. Empty means same origin, which uses the dev proxy |
| `VITE_API_URL` | unset | Used only by the AI chat service |
| `VITE_WS_BASE_URL` | `ws://localhost:8000` | WebSocket address for call notifications |
| `VITE_PUSHER_KEY` | hard-coded | Public Pusher key; must match the backend |
| `VITE_PUSHER_CLUSTER` | `ap2` | Pusher region |

`.env.example` defines `VITE_PUSHER_KEY` twice. The second entry is a placeholder and wins, so remove it if you copy the file.

## Android app

`BACKEND_URL` in `app-frontend/gradle.properties` is compiled into the app. `BackendUrlManager` can override it at run time. The Pusher key is hard-coded in `data/pusher/PusherService.kt`.

## MCP clients

`.vscode/mcp.json` runs `shared-backend/mcp_server.py` from the backend virtual environment. `mcp-config.json` is a second example with extra browser tools. Both are listed in `.gitignore` but are still tracked.
