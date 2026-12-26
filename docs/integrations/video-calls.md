# Video calls

Users can make one-to-one audio and video calls from the web and Android apps. The call itself runs on Jitsi; the backend only creates the session and tells the other person.

## Choose a server

| Server | When | Sign-in |
|---|---|---|
| Public Jitsi (`meet.jit.si`) | Default, or `JITSI_USE_PUBLIC_SERVER=true` | None. For development only |
| 8x8 (`8x8.vc`) | When `JITSI_8X8_APP_ID` and `JITSI_8X8_API_KEY` are set | Token signed by the backend, valid for 1 hour and only for the room of the call |

To use 8x8, create an app in the 8x8 dashboard, generate a key pair, and set the app ID, **private** key and key ID. Quote the key in `.env` so it can span lines:

```dotenv
JITSI_8X8_APP_ID=your_app_id
JITSI_8X8_KID=your_key_id
JITSI_8X8_API_KEY="-----BEGIN PRIVATE KEY-----
your key
-----END PRIVATE KEY-----"
```

## Call flow

```mermaid
sequenceDiagram
    participant A as Caller
    participant B as Backend
    participant C as Recipient
    A->>B: POST /api/jitsi-calls/initiate_call/
    B-->>A: Session with room details
    B->>C: WebSocket event (web)
    C->>B: GET my_active_call/ every 5 s (Android)
    C->>B: POST /api/jitsi-calls/{id}/update_status/ (answer or reject)
    A->>B: update_status/ (end)
```

| Endpoint | Purpose |
|---|---|
| `POST /api/jitsi-calls/initiate_call/` | Call a user by ID |
| `POST /api/jitsi-calls/initiate_call_by_email/` | Call a user by email |
| `POST /api/jitsi-calls/{id}/update_status/` | Answer, reject or end |
| `POST /api/jitsi-calls/{id}/upload_recording/` | Save a recording |
| `GET /api/jitsi-calls/` | The user's own calls. Nobody sees those of others |
| `GET /api/jitsi-calls/my_active_call/`, `active_calls/` | The user's current calls |
| `POST /api/user-presence/heartbeat/` | Stay online |
| `GET /api/user-presence/online_users/` | Who is available |

## Notifications

- **Web:** a WebSocket at `ws://<backend>/ws/video-call/<user_id>/`, handled by `VideoCallManager.tsx` and `useVideoCallWebSocket.ts`. The browser signs in by sending its token as a subprotocol, and only gets events of that user's calls.
- **Android:** `VideoCallManager.kt` asks for an active call every 5 seconds and sends a heartbeat every 30.

`usePusherVideoCall.ts` is an unused earlier version.

## Limits

- On the public server, everyone who knows the name of a room can join it. Use 8x8 for real calls.
- Events pass through an in-memory channel layer, so they only reach users on the same server process. More than one process needs Redis.
