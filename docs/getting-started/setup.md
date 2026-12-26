# Setup

| Part | Needs |
|---|---|
| Backend | Python 3.12 (tested) |
| Web app | Node.js 20.19 or newer (Vite 7 requirement) |
| Android app | Android Studio, JDK 17, Android SDK 36 |

No API keys are needed for the core CRM. Integrations need their own keys; see [Configuration](configuration.md).

## 1. Backend

Run these from `shared-backend/`.

### Create an environment

```powershell
python -m venv venv
```

```powershell
.\venv\Scripts\Activate.ps1
```

### Install dependencies

`pip install -r requirements.txt` currently fails: `django-mcp` needs `mcp~=1.9.2`, but `mcp==1.22.0` is pinned. The app runs without `django-mcp`, so skip it for now:

```powershell
Get-Content requirements.txt | Where-Object { $_ -notmatch '^django-mcp' } | Set-Content "$env:TEMP\crm-requirements.txt"
```

```powershell
pip install -r "$env:TEMP\crm-requirements.txt"
```

On macOS or Linux (the file is UTF-16, and `pywin32` is Windows-only):

```bash
iconv -f UTF-16 -t UTF-8 requirements.txt | tr -d '\r' | grep -vE '^(django-mcp|pywin32)' > /tmp/crm-requirements.txt
pip install -r /tmp/crm-requirements.txt
```

### Create the database

Migrations are not committed, so generate them first. Running only `migrate` finishes without an error but doesn't create the CRM tables.

```powershell
python manage.py makemigrations crmApp
```

```powershell
python manage.py migrate
```

### Add sample data (optional)

Run both commands, in this order:

```powershell
python manage.py seed_data
```

```powershell
python manage.py ensure_all_profiles --fix-orgs
```

`seed_data` alone creates no user profiles, so every list looks empty. The second command adds them.

| Account | Password |
|---|---|
| `admin@crm.com` (superuser) | `admin123` |
| `john.sales@democompany.com` and the other employees | `pass123` |

> `ensure_all_profiles` gives every user a vendor (owner) profile as well, and owners bypass permission checks. To test employee permissions, sign up a separate user and invite them as an employee instead.

`seed_database.py` creates more records, but no vendor profiles, and it uses permission names the app doesn't check. Avoid it until that is fixed.

### Start the server

```powershell
python start_server.py
```

This runs Daphne on port 8000 with WebSocket support. `python manage.py runserver` works too. Open <http://localhost:8000/api/>; a `401` response means the server is up.

## 2. Web app

Run these from `web-frontend/`.

```powershell
npm install
```

```powershell
npm run dev
```

Open <http://localhost:5173>. In development, requests to `/api` are proxied to `http://localhost:8000`, so no `.env` file is needed.

`npm run build` currently fails on a syntax error; see [Known issues](../known-issues.md). `npx vite build` skips type checking and does work.

### Starting from an empty database

1. Sign up in the web app. The new user gets vendor, employee and customer profiles, none linked to an organization.
2. Create an organization under **Settings**. This links the vendor profile to it and creates the default permissions and sales pipeline.

Until step 2 is done, creating customers or leads fails.

## 3. Android app

1. Open `app-frontend/` in Android Studio and let Gradle sync.
2. Check `BACKEND_URL` in `app-frontend/gradle.properties`. It must end in `/api/`.

   | Running on | Value |
   |---|---|
   | Emulator | `http://10.0.2.2:8000/api/` (default) |
   | Physical device | `http://<your-computer-ip>:8000/api/` |

3. Rebuild after changing it, then run the `app` configuration.

For a physical device, both devices must be on the same network, the backend must listen on `0.0.0.0` (which `start_server.py` does), and the firewall must allow port 8000. Find your IP address with:

```powershell
ipconfig
```

## Problems

| Symptom | Cause |
|---|---|
| `no such table: users` | `makemigrations crmApp` was skipped |
| Lists are empty after seeding | `ensure_all_profiles --fix-orgs` was skipped |
| "Organization is required" when creating records | The active profile has no organization; create one in Settings |
| Android can't connect | Wrong `BACKEND_URL`, or the app wasn't rebuilt |
| Analytics requests return `500` | Known bug; see [Known issues](../known-issues.md) |
