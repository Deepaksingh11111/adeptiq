# Adeptiq - Render deployment checklist

This repository contains a Flask API (`backend/`) and a Vite/React frontend (`frontend/`). Deploy them as separate Render services unless you intentionally configure a single-service reverse proxy.

## 1. PostgreSQL safety
- Take a Render PostgreSQL backup/snapshot before deploying schema changes.
- Use the database's **Internal Database URL** in the backend `DATABASE_URL` setting.
- Never run `python seed.py --reset` or `db.drop_all()` against production.

## 2. Backend Web Service
- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `alembic upgrade head && gunicorn wsgi:app --bind 0.0.0.0:$PORT --timeout 120`
- Required environment variables:
  - `APP_ENV=production`
  - `DATABASE_URL=<Render Internal Database URL>`
  - `SECRET_KEY=<long random secret>`
  - `JWT_SECRET_KEY=<different long random secret>`
  - `FRONTEND_ORIGIN=https://<your-frontend-host>` (origin only; no `/` path)
- Optional:
  - `GROQ_API_KEY=<key>`
  - `GROQ_MODEL=llama-3.3-70b-versatile`
  - `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` only for first superadmin bootstrap. Remove bootstrap variables after confirming account creation.

## 3. Frontend Static Site
- Root Directory: `frontend`
- Build Command: `npm ci && npm run build`
- Publish Directory: `dist`
- Environment variable: `VITE_API_URL=https://<your-backend-service>.onrender.com/api`
- Redeploy after changing frontend environment variables; Vite variables are embedded at build time.

## 4. Smoke tests after deploy
1. Open `https://<backend-host>/api/health`; expect JSON with `status: ok`.
2. Open the frontend and verify the login page loads and browser console has no failed asset requests.
3. Test login with a known account.
4. Test role-specific dashboards (superadmin, college admin, teacher, student).
5. Test course listing, course detail, lesson detail, quiz start/submit, lesson completion, and calendar/mastery dashboards.
6. Test college years/classes/subjects and teacher/student assignments with a test tenant.
7. Test notes/flashcard/cheat-sheet regeneration and quiz regeneration. With no Groq key or a model failure, confirm fallback output is returned.
8. Review Render runtime logs and browser Network tab for any 4xx/5xx responses.

## Important limitations
A successful build or `/api/health` response does not prove every workflow works. Complete the smoke tests with representative accounts and data before presenting the site. This project does not include an automated end-to-end browser test suite in this ZIP. Do not promise zero errors without running those tests against the deployed database and environment.
