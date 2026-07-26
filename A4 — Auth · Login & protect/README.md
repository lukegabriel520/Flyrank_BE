# A4 — Auth · Login & protect

Secure FastAPI backend for the FlyRank Backend Track. Users **sign up**, **log in**, and **log out** via **Supabase Auth**. Protected routes require a valid JWT (`Authorization: Bearer <token>`). Passwords are never stored or hashed in this app — Supabase is the Identity Provider.

## Setup

1. Create a free [Supabase](https://supabase.com) project.
2. **Project Settings → API** — copy **Project URL** and **anon** key (not `service_role`).
3. **Authentication → Providers → Email** — turn **Confirm email** off for local practice.
4. Copy env template and fill in real values:

```bash
copy .env.example .env
```

```
SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SUPABASE_KEY=your_anon_key
PORT=8000
```

Never commit `.env`. It is listed in `.gitignore`.

5. Install dependencies (from this folder):

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r librariesneeded.txt
```

## Run

```bash
python -m uvicorn firstapi:app --reload --port 8000
```

Then open:

- API: http://127.0.0.1:8000/
- Swagger UI: http://127.0.0.1:8000/docs

## API reference

| Method | Path | Auth required | Purpose |
|--------|------|---------------|---------|
| POST | `/auth/signup` | No | Create account (`email`, `password`) → **201** |
| POST | `/auth/login` | No | Authenticate → **200** + `access_token`, `refresh_token` |
| POST | `/auth/logout` | Yes (Bearer JWT) | End session → **204** |
| GET | `/protected/profile` | Yes (Bearer JWT) | Current user id, email, created_at → **200** |
| GET | `/public/info` | No | Public welcome message → **200** |

Also available (same guard as profile): `GET /protected/dashboard`.

## Swagger UI

Interactive docs at `/docs`. Use **Authorize**, paste an `access_token` from `/auth/login` (without the `Bearer ` prefix), then Try it out on locked routes.

![Swagger UI with Bearer auth](swagger.png)

## Quick test (PowerShell)

```powershell
curl.exe -i -X POST http://127.0.0.1:8000/auth/login -H "Content-Type: application/json" --data-binary "@signup.json"
curl.exe -i http://127.0.0.1:8000/protected/profile -H "Authorization: Bearer PASTE_ACCESS_TOKEN"
curl.exe -i http://127.0.0.1:8000/public/info
```
