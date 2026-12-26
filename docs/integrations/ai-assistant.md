# AI assistant

Users can ask about CRM data, or change it, in plain language. The assistant runs in the web app, the Android app and the Telegram bot, and uses Google Gemini (`gemini-2.5-flash`).

## Set up

1. Create an API key in Google AI Studio.
2. Set `GEMINI_API_KEY` in `shared-backend/.env` and restart the backend.
3. Check `GET /api/gemini/status/`.

## How it works

`crmApp/services/gemini_service.py`:

1. Loads the user's profile, organization, roles and permissions.
2. Builds a system prompt from them (`_build_system_prompt`).
3. Gives Gemini about 40 tools (`_create_crm_tools`) covering customers, leads, deals, issues, activities, orders, staff and roles.
4. Streams the answer to the web and Android apps as server-sent events. Telegram gets it as messages.
5. Saves the conversation in `GeminiConversation`.

Tools check the user's permissions and only return data from their organization.

| Endpoint | Purpose |
|---|---|
| `POST /api/gemini/chat/` | Send a message; streams the reply |
| `GET /api/gemini/conversations/` | List saved conversations |
| `GET /api/gemini/conversations/<id>/` | Open one. Broken: returns 405, see [Known issues](../known-issues.md) |
| `DELETE /api/gemini/conversations/<id>/` | Delete one |
| `GET /api/gemini/status/` | Check configuration |

## Voice

The web app uses the browser's speech recognition and speech output (`useSpeechToText`, `useTextToSpeech` in `features/messages/hooks`). Android uses the system speech recognizer. No audio goes through the backend.

## MCP server

`shared-backend/mcp_server.py` offers 57 similar tools to external MCP clients such as VS Code or Claude. They live in `mcp_tools/`, one file per area.

```powershell
python mcp_server.py
```

- It uses the stdio transport. `.vscode/mcp.json` is a ready-made configuration.
- **No user is set when it runs on its own**, so tools that check permissions refuse with "No user context available". It needs a way to sign in before it is useful to external clients.
- `asgi.py` also mounts it at `/mcp` if `django-mcp` is installed, but that package currently conflicts with the others.

## Two sets of tools

The Gemini tools and the MCP tools are separate implementations of the same operations. `mcp_proxy.py` was meant to connect them, but nothing uses it, and its tool lookup finds no tools with the installed FastMCP version. When changing a tool, check both places, or merge them as part of the rework.
