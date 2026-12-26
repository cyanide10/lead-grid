# Android app

Kotlin and Jetpack Compose with Material 3. Package `too.good.crm`, minimum SDK 24, target SDK 36, Gradle 8.13.

## Layout

```
app-frontend/app/src/main/java/too/good/crm/
├── MainActivity.kt      Entry point and navigation graph
├── data/
│   ├── api/             Retrofit interfaces, ApiClient and error texts
│   ├── model/           Request and response types
│   ├── repository/      One repository per area, used by the view models
│   ├── rbac/            Permission checks
│   ├── pusher/          Pusher client
│   ├── UserRole.kt      UserSession: the signed-in user, organization and mode
│   └── BackendUrlManager.kt   Run-time backend address
├── features/            One package per screen area: Compose screens and view models
└── ui/                  Shared components, navigation, theme, video call UI
```

Screens call a view model, which calls a repository, which calls a Retrofit service. Dependencies are created by hand; there is no dependency injection library.

## Conventions

- **Retrofit services return the data itself**, not `Response<T>`. Failures are exceptions; `userMessage()` in `data/api/ApiErrors.kt` turns them into text for the user, with the server's reason.
- **Repositories catch them:** wrap calls in `safeApiCall { }` (gives a `NetworkResult`) or `apiResult(...) { }` (gives a `Result`). Handle a `NetworkResult` with `fold(onSuccess, onFailure)`.
- **Get services from `ApiClient` on every call** (`private val apiService get() = ApiClient...`), so that a changed backend address applies at once.
- **Check nullability against the server.** Gson leaves a missing field `null` even if its Kotlin type isn't nullable, and the app crashes later, somewhere else. Use `@JsonAdapter(IdAdapter::class)` for fields that are an ID in one answer and an object in another.
- **Lists:** `load()` in the view models cancels the previous request, and `refresh()` repeats the last one with its filters.
- **Signing in and switching profiles** go through `UserSession.start()` and `ProfileViewModel.switchProfile()`, which also load the permissions (`PermissionInitializer`). `UserSession.homeRoute` is the page to open next.

## Networking

- The backend address comes from `BACKEND_URL` in `gradle.properties`, unless `BackendUrlManager` overrides it.
- `ApiClient` sends the legacy `Authorization: Token <token>` header, while the web app uses JWT.
- Requests are logged in debug builds only, without tokens, and without the content where it has passwords or codes.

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

There are no automated tests.
