# Web frontend

React 19, TypeScript, Vite 7, Chakra UI v3 and Tailwind 4. Server data goes through TanStack Query, routing through React Router 7.

## Layout

```
web-frontend/src/
├── main.tsx         Entry point
├── App.tsx          Providers, and what is on every page: notifications and calls
├── AppRoutes.tsx    All routes, and who can open them
├── features/        Feature modules: customers, deals, leads, issues, activities,
│                    employees, messages, orders, payments, vendors
├── pages/           Older page components, some still routed
├── components/      Shared UI: auth, dashboard, guards, settings, team, video, ui
├── contexts/        Signed-in user, account mode, profile and permissions
├── hooks/           Shared hooks (queries, mutations, RBAC, Pusher, call WebSocket)
├── services/        API calls that aren't tied to a feature
├── lib/             apiClient.ts (Axios: adds the token, renews it on 401),
│                    session.ts (what the browser stores), queryClient.ts
├── config/          Endpoint list (api.config.ts) and design constants
├── theme/           Chakra theme and tokens
├── schemas/, types/, utils/, shared/
```

Import aliases: `@/` is `src/`, `@features/` is `src/features/` and `@shared/` is `src/shared/`. They are defined in both `tsconfig.app.json` and `vite.config.ts`.

### Half-finished migration

The app was being moved from `pages/` to `features/`, and many pages exist in both. `AppRoutes.tsx` decides which one is live:

- **From `features/`:** customers, deals, leads, activities, issues (vendor side), messages.
- **From `pages/`:** login, signup, dashboard, settings, employees, team, and all client and employee pages.

137 of 431 source files can't be reached from `main.tsx`. Before editing a page, check in `AppRoutes.tsx` that it is the copy in use. The type check only covers files in use.

### Feature modules

A feature holds its own `components/`, `hooks/`, `pages/`, `schemas/` and `services/`, and exports its public parts from `index.ts`. Import from the module (`@/features/customers`) rather than reaching into its folders. `features/customers` is the best example to copy.

## Routes

| Area | Routes | Profiles |
|---|---|---|
| Public | `/login`, `/signup`, `/verify-telegram` | Anyone |
| CRM | `/dashboard`, `/customers`, `/sales`, `/activities`, `/issues`, `/settings` | Vendor, employee |
| CRM details | `/customers/:id`, `/deals/:id`, `/leads/:id`, `/activities/:id`, `/issues/:id`, `/employees/:id`, each with `/edit` | Vendor, employee |
| Staff | `/employees`, `/team` | Vendor |
| Messages | `/messages` | All |
| Employee | `/employee/dashboard`, `/employee/tasks`, `/employee/activities`, `/employee/customers`, `/employee/settings` | Employee |
| Client portal | `/client/dashboard`, `/client/vendors`, `/client/orders`, `/client/orders/:id`, `/client/issues`, `/client/issues/:id`, `/client/messages`, `/client/settings` | Customer |
| Debug | `/debug/permissions` | Vendor, employee |

There is no `/leads` or `/deals` list page; both are part of `/sales`.

`ProtectedRoute` checks login and profile type. `PermissionRoute` checks one permission. Both only control what the user sees; the backend enforces access.

## Data and state

- **Requests:** `api.get<T>()` and the others in `lib/apiClient.ts` return the data, and throw an `APIError` with `message`, `status` and `errors`. Show it with `getErrorMessage(error, fallback)`.
- **Reading:** `useOrganizationQuery` waits for the active organization and adds it to the filters.
- **Changing:** `useNotifyingMutation` shows a notification with the server's reason if it fails, and reloads the affected data.
- **Session:** `session.start()` and `session.end()` in `lib/session.ts` are the only places that store or remove tokens. Both also forget the previous user's data.
- **Sales board:** `features/deals/utils/salesBoard.ts` decides which column a lead or deal is in. The Android app has the same rules in `features/sales/SalesBoard.kt`; change both.
- Queries are cached and saved to `localStorage` for 24 hours, or until the user signs out. Clear it when stale data gets in the way of debugging.
- Tokens are also kept in `localStorage`: `accessToken`, `refreshToken` and the legacy `authToken`.
- Sales data refreshes every 10 seconds, and messages every 5 to 30 seconds in addition to Pusher events.

## Commands

| Command | Purpose |
|---|---|
| `npm run dev` | Development server on port 5173 |
| `npm run build` | Type check and build |
| `npm run lint` | ESLint. Reports about 470 older problems |
| `npm run preview` | Serve the build |

There are no automated tests.
