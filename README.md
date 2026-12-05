# Adeptiq — Adaptive & Personalized LMS

Session-independent, dual-mode learning platform: **Classroom** courses for institutions and **Self-Paced** AI courses for independent learners — in the same account, with the same adaptive engine.

* **Frontend:** React 18 + Vite + Tailwind CSS (light/dark, responsive)
* **Backend:** Flask + SQLAlchemy (SQLite out of the box, PostgreSQL via `DATABASE_URL`) + JWT
* **AI:** Groq (OpenAI-compatible, JSON mode) with a deterministic **offline fallback generator**, so everything works with no API key.

## Quick start

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # optional: add GROQ_API_KEY, DATABASE_URL
python seed.py --reset                                 # demo data (add --skip-first-login to bypass the forced password change)
python run.py                                          # http://127.0.0.1:5000

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev                                            # http://localhost:5173  (proxies /api to :5000)
```

Tests: `cd backend && pytest -q` (17 tests: auth, roles, first-login, tenant isolation, adaptive loop, sharing, academic structure).

Project documents: `PROJECT_AUDIT.md` (what exists, tables, endpoints, bugs found) and `IMPLEMENTATION_CHECKLIST.md` (status of every planned feature and the demo walkthrough).

### Demo accounts (password `Demo@1234`)

| Role | Email |
|---|---|
| Super Admin | super@adeptiq.demo |
| College Admin | cadmin@adeptiq.demo |
| Teacher | teacher@adeptiq.demo |
| Classroom Student | student@adeptiq.demo |
| Self-Study Student | learner@adeptiq.demo |

College admin, teacher and classroom student are seeded with `must_change_password=True`, so their first login lands on `/first-login-setup` (unless seeded with `--skip-first-login`).
Extra demo people: `priya@adeptiq.demo` (teacher), `rahul@`, `neha@`, `amit@adeptiq.demo` (students). `seed.py` also creates the class **BCA Semester 5** (sections A and B, 3 subjects, 4 teacher assignments).
`seed.py` also prints a share code for a public self-paced pack you can import from another account.

## Structure

```
backend/
  app/
    models.py            tenants, users, courses, enrollments, modules, lessons, assessments, question_bank,
                         knowledge_states, timeline_events (+ attempts/responses, notifications, batches, messages, settings)
    security.py          JWT guard (api_user), RBAC, tenant scoping, password policy
    services/
      kt.py              Bayesian Knowledge Tracing (pure functions)
      adaptive.py        serve tiered questions, grade, update mastery, inject remedial / fast-track, timeline
      generator.py       LLM + offline generator, pack validation (normalize_pack), remedial/advanced generation
      syllabus.py        text / numbered / JSON / PDF syllabus parser
      packs.py           persist / export .adeptiq.json packs, share codes
    routes/              auth.py  courses.py  learning.py  admin.py
  seed.py   run.py   tests/test_api.py
frontend/src/
  context/               ThemeContext (light/dark, synced to backend), AuthContext
  components/            Layout (crimson utility bar + main nav), Timeline, CalendarCard, MasteryWidget, ShareModal, …
  pages/                 Landing, Login/Register, FirstLoginSetup, Home, Dashboard, Courses, CoursePlayer,
                         LessonReader, QuizPage, AIStudio, SharedLibrary, Profile, Settings, Messages, Admin
```

## Academic structure (College Admin)

College -> Academic Year -> Class -> Section -> Subject -> Teacher -> Students. College Admins manage it in **Academics** (classes, sections, subjects, teacher assignments, student placement). Teachers see their own classes in **My Classes**; students see their subjects and teachers on **Home**. Deleting a class/subject/year is refused while it is still in use. A student belongs to one class per academic year (moving needs an explicit confirmation). A super admin picks the institution first. API: `/api/college/*` (admin), `/api/teaching/*` (teacher and student views).

Database upgrades: the academic tables are new, so `db.create_all()` (run on start-up) adds them to an existing database without touching existing records. Back up your database before deploying schema changes; adding columns to existing tables will need Alembic migrations (not set up yet).

## Look and feel

Neutral cool-gray surfaces with a single Microsoft-style blue (`brand` colour tokens in `frontend/src/index.css`, one set per theme), Segoe UI / system fonts, small corner radii and no gradients or shadows. Layouts are responsive from phones (360 px) to wide laptops; below 1024 px the main navigation collapses into a Menu button. The logo is shown from `frontend/public/logo-light.jpg` and `logo-dark.jpg` (trimmed copies of `src/logo2.jpeg` and `src/logo1.jpeg`).

## How the adaptive engine works

* Every answer updates a per-`(user, course, concept_tag)` **mastery probability** with BKT (`P_INIT .30, P_LEARN .15, P_SLIP .10, P_GUESS .20`). Using a hint, answering in <2 s, or an easy question weaken the evidence of knowing; correct hard answers strengthen it.
* **Quizzes are adaptive:** per concept the server serves the question tier (easy/medium/hard) that matches current mastery. Correct answers are never sent to the browser before grading.
* **< 60 % on a concept** → a personal remedial micro-lesson (explanation style rotates each round) + targeted practice quiz + timeline items are injected. Personal content is stored with `owner_user_id`, so one learner's adaptation never changes the shared course or other students.
* **Diagnostic ≥ 85 %** → fast-track: an advanced challenge lesson + hard quiz are unlocked and *Skip basics* marks the easy modules complete.
* **Spaced revision:** each concept gets a `next_review_due` (1 / 3 / 7 / 14 days by mastery) and a "Revise: …" timeline event.

## Theme

Light, Dark or **System** (default). System follows the browser/OS and updates live when it changes. The choice is saved in `localStorage` (applied before first paint, no flash) and in the user's profile (`theme_preference`), so it follows them across devices.

## Roles & first-login flow

`super_admin` → tenants, global settings, all users · `college_admin` → own tenant's users, batches, analytics · `teacher` → classroom courses, enrolment, assignments, student mastery · `classroom_student` → classroom + personal self-paced courses · `self_student` → free self-registration, unlimited self-paced courses, sharing.

Admin-provisioned users get a generated temporary password and `must_change_password=True`. **The backend enforces this**: every endpoint except `/auth/me`, `/auth/first-login-setup`, `/auth/logout` returns `403 PASSWORD_CHANGE_REQUIRED` until the password is changed; the React guard also redirects to `/first-login-setup`. Everyone can later change password (current password required), profile, avatar and theme from `/settings`.

## Sharing

Share modal → invite code `ADQ-XXXX` (4 chars from an unambiguous alphabet), link `/shared-library?code=…`, optional public listing, and `.adeptiq.json` export/import. Forking creates an independent copy with its own progress. **Classroom courses are never public** and can only be previewed/forked by staff of the same institution (exports contain answer keys).

## Security notes

Passwords hashed (Werkzeug); JWT 8 h; user + tenant re-checked on every request (deactivation is immediate); tenant-scoped admin queries; all imported/AI packs pass `normalize_pack` (size/type limits); lesson Markdown rendered without raw HTML; user text sent to the LLM is stripped of markup characters and fenced in tags. **Not included:** rate limiting / login lockout, email delivery (temporary passwords are shown once to the admin), token revocation on logout. Put the API behind HTTPS and add a rate limiter (e.g. Flask-Limiter) before production.

## Known limitations

* Offline generator output is a structural scaffold (generic notes, template questions) — set `GROQ_API_KEY` for real subject content. The seeded *Design and Analysis of Algorithms* course is hand-written.
* "Active sessions" shows the current device only (stateless JWT).
* Direct messages are limited to users in the same institution (super admin can message anyone); independent learners have no contacts.
* Database changes are managed with Alembic. Run `alembic upgrade head` before serving the updated backend; do not run `seed.py --reset` against production.

## Deploy (Render + Postgres, free tier works)

1. Push this folder to GitHub.
2. **Postgres:** Render -> New -> PostgreSQL. Copy its *Internal Database URL*.
3. **API:** New -> Web Service -> root dir `backend`, build `pip install -r requirements.txt`, start `alembic upgrade head && gunicorn wsgi:app --bind 0.0.0.0:$PORT --timeout 120`.
   Env vars: `APP_ENV=production`, `DATABASE_URL=<url from step 2>`, `SECRET_KEY` and `JWT_SECRET_KEY` (long random strings), `FRONTEND_ORIGIN=https://<your-frontend-url>`, optional `GROQ_API_KEY`.
   Set `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and optionally `ADMIN_NAME` for the first deployment to bootstrap a superadmin, then remove those bootstrap variables after confirming the account exists. Never run `seed.py --reset` on production.
4. **Frontend:** New -> Static Site -> root dir `frontend`, build `npm install && npm run build`, publish `dist`. Env var `VITE_API_URL=https://<your-api>.onrender.com/api`. The `_redirects` / `vercel.json` files make page refreshes work. Vercel or Netlify work the same way.
5. Put the final frontend URL in the API's `FRONTEND_ORIGIN` and redeploy the API.

## Content regeneration and AI fallback

Course editors can regenerate lesson notes, flashcards, cheat sheets, or all lesson assets from the lesson reader. Editors can also create a fresh quiz version from a module card. Each action attempts the configured Groq model first; if the model is missing, times out, returns invalid JSON, or produces incomplete output, Adeptiq creates a local fallback instead and reports which source was used. Existing quiz versions and their attempt history are preserved when a new quiz is generated.

The regeneration endpoints are:

- `POST /api/lessons/<lesson_id>/regenerate` with `{ "asset": "notes|flashcards|cheat_sheet|all" }`
- `POST /api/modules/<module_id>/regenerate-quiz`

These endpoints require the same course-edit permission as other shared course content edits. Configure `GROQ_API_KEY` on the backend for AI-generated content; fallback generation works without it.
