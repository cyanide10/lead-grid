# Real-time updates

Three mechanisms keep the apps up to date:

| Mechanism | Used for |
|---|---|
| Pusher | New messages, read receipts, unread counts, issue changes |
| WebSocket | Incoming calls in the web app; see [Video calls](video-calls.md) |
| Polling | Leads and sales (10 s), messages (5 to 30 s), incoming calls on Android (5 s) |

## Set up Pusher

1. Create a Channels app at [pusher.com](https://pusher.com).
2. Backend: set `PUSHER_APP_ID`, `PUSHER_KEY`, `PUSHER_SECRET` and `PUSHER_CLUSTER`.
3. Web app: set `VITE_PUSHER_KEY` and `VITE_PUSHER_CLUSTER` to match.
4. Android: change the key in `data/pusher/PusherService.kt`. It is hard-coded.

If the keys don't match, everything still loads, but updates arrive only through polling.

## Channels and events

Each user has one private channel, `private-user-<user id>`. `POST /api/pusher/auth/` checks that users only subscribe to their own.

| Event | Sent when |
|---|---|
| `new-message` | A message is sent (to both people) |
| `conversation-updated` | A conversation has new activity |
| `message-read` | The recipient reads a message |
| `unread-count-updated` | The unread count changes |
| `issue-created`, `issue-updated`, `issue-status-changed` | An issue changes |

Events are sent by `crmApp/services/pusher_service.py`. In the web app, subscribe with `usePusherChannel` from `hooks/usePusher.ts`.

There are no events for customers, leads, deals or activities. Lists of those only change on refresh or polling.
