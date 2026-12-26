# Telegram bot

The bot gives users the [AI assistant](ai-assistant.md) in a private Telegram chat, with the same permissions as in the web app. Group messages are ignored.

## Set up

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. Set `TG_BOT_TOKEN` in `shared-backend/.env`.
3. If the bot isn't called `LeadGrid_bot`, add `TG_BOT_USERNAME = "your_bot"` to `crmAdmin/settings.py`. Account links use it.
4. Start the backend, then choose one of the options below.

### Local development: polling

No public address needed. Run in a second terminal, from `shared-backend/`:

```powershell
python telegram_poller.py
```

It fetches messages from Telegram and passes them to `http://localhost:8000/api/telegram/webhook/`. Telegram refuses polling while a webhook is set, so delete any webhook first.

### Public server: webhook

Set `BACKEND_URL` in `.env` to the public HTTPS address (an ngrok address works), then run:

```powershell
python setup_telegram_webhook.py
```

### Check or remove the webhook

```powershell
Invoke-RestMethod "https://api.telegram.org/bot$env:TG_BOT_TOKEN/getWebhookInfo"
```

```powershell
Invoke-RestMethod "https://api.telegram.org/bot$env:TG_BOT_TOKEN/deleteWebhook"
```

These need `TG_BOT_TOKEN` set in the current terminal.

## Linking an account

| Method | How |
|---|---|
| Link from the web app | `/api/telegram/generate-link/` returns a `t.me` link and a 6-character code, both valid for 5 minutes |
| Email and password | Send `/start` or `/login <email>`, then the password |
| Phone number | A code is sent by SMS and confirmed at `/verify-telegram`. Needs Twilio |
| Telegram Login Widget | `/api/telegram/auth/` and `/api/telegram/link/` |

## Commands

| Command | Action |
|---|---|
| `/start`, `/login`, `/logout` | Link or unlink the account |
| `/me` | Show the linked account |
| `/profiles`, `/switch` | List profiles, change the active one |
| `/permissions` | Show current permissions |
| `/features`, `/actions` | Show what the bot can do |
| `/clear` | Clear the conversation |
| `/help` | List commands |

Anything else goes to the assistant.

## Code

| File | Purpose |
|---|---|
| `viewsets/telegram.py`, `telegram_commands.py` | Webhook and commands |
| `viewsets/telegram_auth.py`, `telegram_link_generator.py`, `phone_verification.py` | Account linking |
| `services/telegram_service.py` | Telegram Bot API client |
| `services/telegram_auth_service.py`, `telegram_rbac_service.py` | Sign-in and permissions |

## Security gaps

- The webhook doesn't check the secret token, so anyone who knows the address can send fake messages.
- `/api/telegram/webhook/set/` and `/api/telegram/webhook/info/` need no login.
- Signing in with a password leaves it in the Telegram chat history. Prefer the link.

See [Known issues](../known-issues.md).
