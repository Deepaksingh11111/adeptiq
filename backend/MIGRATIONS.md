# Database migrations (Alembic)

Run from `backend/` with the same environment variables as the app (DATABASE_URL etc.):

    pip install -r requirements.txt
    alembic upgrade head          # applies 0001 (baseline, no-op) and 0002 (additive)
    alembic current               # should print 0002

**Deploy order matters.** The updated models read new columns on `courses` and `lessons`.
Run `alembic upgrade head` BEFORE the new code serves traffic. On Render, change the start command to:

    alembic upgrade head && gunicorn wsgi:app --bind 0.0.0.0:$PORT --timeout 120

**Back up the database first** (Render dashboard snapshot or `pg_dump`).

0002 only adds nullable/defaulted columns, one index set and one table (`course_versions`). It deletes nothing,
and existing courses get `status='published'`. Downgrade is deliberately a no-op; restore from backup instead.

## Verify (SQLite copy of your data, then Postgres)
    cp adeptiq.db /tmp/check.db && DATABASE_URL=sqlite:////tmp/check.db alembic upgrade head
    python -m pytest -q           # existing 17 tests must still pass


## Render configuration

- If Render **Root Directory** is `backend`: Build Command `pip install -r requirements.txt`; Start Command `alembic upgrade head && gunicorn wsgi:app --bind 0.0.0.0:$PORT --timeout 120`.
- If Render **Root Directory**** is the repository root: Build Command `pip install -r backend/requirements.txt`; Start Command `cd backend && alembic upgrade head && gunicorn wsgi:app --chdir backend --bind 0.0.0.0:$PORT --timeout 120`. Prefer setting Root Directory to `backend`.
- Frontend static site: Root Directory `frontend`; Build Command `npm ci && npm run build`; Publish Directory `dist`; set `VITE_API_URL` to `https://<backend-service>.onrender.com/api`.
- Backend environment: `APP_ENV=production`, `DATABASE_URL` (Render **Internal** PostgreSQL URL), `SECRET_KEY`, `JWT_SECRET_KEY`, `FRONTEND_ORIGIN` (exact frontend origin), optional `GROQ_API_KEY`, optional `GROQ_MODEL=llama-3.3-70b-versatile`.
- Keep secrets only in Render Environment settings; never commit `.env`.

The startup migration is intentionally run before Gunicorn. Take a database backup before the first deployment. Do not run `seed.py --reset` on production.
