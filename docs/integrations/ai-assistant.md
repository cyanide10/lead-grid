# AI assistant

Users can ask about CRM data, or change it, in plain language. The assistant runs in the web app, the Android app and the Telegram bot, and uses Google Gemini (`gemini-2.5-flash`).

## Set up

1. Create an API key in Google AI Studio.
2. Set `GEMINI_API_KEY` in `shared-backend/.env` and restart the backend.
3. Check `GET /api/gemini/status/`.

## How it works

`crmApp/services/gemini_service.py` holds the conversation. What Gemini is told and can do is in `crmApp/services/gemini/`:

1. `user_context.py` loads the user's profile, organization, roles and permissions.
2. `system_prompt.py` builds the system prompt from them.
3. `tools/` has about 40 tools, one file per area, for customers, leads, deals, issues, activities, orders, staff and roles.
4. The answer is streamed to the web and Android apps as server-sent events. Telegram gets it as messages.
5. The conversation is saved in `GeminiConversation`. The web app opens it again after a reload.

Tools only return data from the user's organization, and check the same permissions as the API. Customers only get their own data. The permission a tool needs is set in its `@tool(...)`.

| Endpoint | Purpose |
|---|---|
| `POST /api/gemini/chat/` | Send a message; streams the reply |
| `GET /api/gemini/conversations/` | List saved conversations |
| `GET /api/gemini/conversations/<id>/` | Open one |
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
- `asgi.py` also mounts it at `/mcp` if `django-mcp` is installed. It isn't in `requirements.txt`, because it needs an older version of `mcp`.

## Two sets of tools

The Gemini tools and the MCP tools are separate implementations of the same operations. What they share, such as moving a lead or inviting an employee, is in `crmApp/services/`. `mcp_proxy.py` was meant to connect them, but nothing uses it, and its tool lookup finds no tools with the installed FastMCP version. When changing a tool, check both places, or merge them as part of the rework.
