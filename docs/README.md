# Documentation

Everything here was written from the code, not from earlier notes. Setup steps and backend behaviour were tested on 2026-12-26 and 27 (Windows, Python 3.12, Node 26). The Android code was compiled and its API calls were tested against the backend, but the app wasn't built with Gradle or run on a device.

**Planning the rework? Start with [Known issues](known-issues.md).** It lists what is broken today, how each problem was confirmed, and a suggested order of work.

## Get started

| Document | Use it to |
|---|---|
| [Setup](getting-started/setup.md) | Run the backend, web app and Android app locally |
| [Configuration](getting-started/configuration.md) | Look up environment variables and app settings |

## Understand the system

| Document | Covers |
|---|---|
| [Overview](architecture/overview.md) | The parts, how they talk to each other, and the main concepts |
| [Backend](architecture/backend.md) | Django project layout, request flow, management commands |
| [Web frontend](architecture/web-frontend.md) | React app layout, routes, data fetching |
| [Android app](architecture/android.md) | Kotlin/Compose app layout, networking, screens |
| [Data model](architecture/data-model.md) | Models, tables and relationships |
| [Auth and permissions](architecture/auth-and-permissions.md) | Login, tokens, profiles, roles |
| [API reference](api-reference.md) | All REST and WebSocket endpoints |

## Integrations

| Document | Covers |
|---|---|
| [AI assistant](integrations/ai-assistant.md) | Gemini chat and the MCP server |
| [Telegram bot](integrations/telegram.md) | Bot setup, commands, account linking |
| [Video calls](integrations/video-calls.md) | Jitsi / 8x8 calls and presence |
| [Real-time updates](integrations/realtime.md) | Pusher channels, events, polling |
| [Linear](integrations/linear.md) | Issue sync |

## Product and design

| Document | Covers |
|---|---|
| [Design system](design/design-system.md) | Colours, spacing, and where the tokens live in code |
| [PRD (PDF)](PRD.pdf) | Original product requirements |

## Keeping these docs useful

- Update the matching document in the same change as the code. Don't add a new file per fix or feature; commit messages and pull requests are the place for that.
- When you fix something in [Known issues](known-issues.md), delete its entry.
- Never put real keys, tokens or passwords in documentation.
