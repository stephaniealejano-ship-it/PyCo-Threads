# Deployment Guide (Docker & Reflex Cloud)

## Prerequisites

Ensure `.env` contains your Supabase credentials:

```env
SUPABASE_URL=your_supabase_project_url
SUPABASE_KEY=your_supabase_anon_or_publishable_key
```

---

## Option 1: Docker

Build and start the production container:

```bash
docker compose up --build -d
```

- Frontend: `http://localhost:3000`
- Backend API/WebSocket: `http://localhost:8000`
- Stop containers: `docker compose down`

> If deploying to a remote server/VM, set `API_URL=https://your-domain.com:8000` (or your reverse-proxied backend URL) in `.env`.

---

## Option 2: Reflex Cloud

1. Authenticate with Reflex Cloud:
   ```bash
   uv run reflex login
   ```
2. Deploy the app with environment variables from `.env`:
   ```bash
   uv run reflex deploy --envfile .env
   ```
3. Check deployment status & logs:
   ```bash
   uv run reflex cloud apps list
   ```
