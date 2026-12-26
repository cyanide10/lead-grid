# Android app

Kotlin and Jetpack Compose with Material 3. Package `too.good.crm`, minimum SDK 24, target SDK 36, Gradle 8.13.

## Layout

```
app-frontend/app/src/main/java/too/good/crm/
├── MainActivity.kt      Entry point and navigation graph
├── data/
│   ├── api/             Retrofit interfaces and ApiClient
│   ├── model/, models/  Request and response types
│   ├── repository/      One repository per area, used by the view models
│   ├── rbac/            Permission checks
│   ├── pusher/          Pusher client
│   └── BackendUrlManager.kt   Run-time backend address
├── features/            One package per screen area: Compose screens and view models
└── ui/                  Shared components, navigation, theme, video call UI
```

Screens call a view model, which calls a repository, which calls a Retrofit service. Dependencies are created by hand; there is no dependency injection library.

## Networking

- The backend address comes from `BACKEND_URL` in `gradle.properties`, unless `BackendUrlManager` overrides it. Note that `BackendUrlManager.resetToDefault` goes to a fixed address on a developer's network, not to the configured value.
- `ApiClient` sends the legacy `Authorization: Token <token>` header, while the web app uses JWT.
- Full request and response bodies are logged, including credentials. Turn this off for release builds.

## Screens

| Area | Navigation routes |
|---|---|
| Account | `main`, `login`, `signup`, `settings` |
| CRM | `dashboard`, `customers`, `leads`, `deals`, `sales`, `activities`, plus detail and edit screens |
| Staff | `team`, `employees`, `employee-detail`, `employee-edit` |
| Communication | `messages`, `chat`, `ai-assistant` |
| Vendor issues | `vendor-issues`, `vendor-issue-detail` |
| Client portal | `client-dashboard`, `my-vendors`, `my-orders`, `payments`, `issues`, `issue-detail`, `create-issue` |

## Libraries

Retrofit 3, OkHttp 4, Coroutines, Navigation Compose, Accompanist, `pusher-java-client` and the Jitsi Meet SDK. The app asks for camera and microphone access for calls and voice input.

## Build

```powershell
.\gradlew.bat assembleDebug
```

Run it from `app-frontend/`. Release builds aren't minified, and no signing configuration is set up.
