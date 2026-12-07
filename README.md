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
                         LessonReader, QuizPage, CourseStudio, SharedLibrary, Profile, Settings, Messages, Admin
```

## Academic structure (College Admin)

College -> Academic Year -> Class -> Section -> Subject -> Teacher -> Students. College Admins manage it in **Academics** (classes, sections, subjects, teacher assignments, student placement). Teachers see their own classes in **My Classes**; students see their subjects and teachers on **Home**. Deleting a class/subject/year is refused while it is still in use. A student belongs to one class per academic year (moving needs an explicit confirmation). A super admin picks the institution first. API: `/api/college/*` (admin), `/api/teaching/*` (teacher and student views).

Database upgrades: the academic tables are new, so `db.create_all()` (run on start-up) adds them to an existing database without touching existing records. Back up your database before deploying schema changes; adding columns to existing tables will need Alembic migrations (not set up yet).

## Teacher study materials and quizzes (per class + subject)
A teacher opens **My classes → Materials & quizzes** on any subject they are assigned to (`/teaching/:assignmentId`).

- **Study materials**: typed notes (Markdown), web links, or uploaded files (PDF, Word, PowerPoint, Excel, text, image; max 8 MB; stored in the database). Students of that class/section are notified.
- **Quizzes, manual**: create a quiz, add questions with 2-6 options, mark the correct answer, optional explanation. Edit or delete any question.
- **Quizzes, AI-generated**: choose a topic and/or one of your study materials (notes, text and PDF files are read), number of questions (1-20) and difficulty. Questions are drafted in a mix of multiple choice, fill in the blank and match the following; the teacher can edit them before publishing. If the AI fails nothing is saved and the teacher presses **Retry** (there are deliberately no placeholder questions). Manual and AI questions can be mixed in one quiz.
- **Publish / unpublish**: quizzes are drafts, invisible to students, until published. Optional time limit.
- **Results**: per-student attempts, best and latest score, and the class average.
- **Students** see their subjects on Home (`/subjects/:id`) with materials and published quizzes. Correct answers are never sent to the browser before grading; unanswered or timed-out questions count as wrong; a quiz can be retaken (best score is shown).
- **Access rules**: a teacher can only manage content they created for an assignment they still hold; a student only sees content for their own class/section and a subject that belongs to their class.

API (all under `/api/teaching`): `assignments/:id/materials`, `materials/:id`, `materials/:id/download`, `assignments/:id/quizzes`, `quizzes/:id`, `quizzes/:id/questions`, `quiz-questions/:id`, `quizzes/:id/ai-generate`, `quizzes/:id/publish`, `quizzes/:id/results`, `my-subjects/:subjectId/content`, `class-quizzes/:id/start`, `class-quizzes/:id/submit`.
New tables: `study_materials`, `class_quizzes`, `class_quiz_questions`, `class_quiz_attempts` (migration `0003`, additive). AI needs `GROQ_API_KEY`; without it teachers can still write quizzes manually.

## Look and feel

Neutral cool-gray surfaces with a single Microsoft-style blue (`brand` colour tokens in `frontend/src/index.css`, one set per theme), Segoe UI / system fonts, small corner radii and no gradients or shadows. Layouts are responsive from phones (360 px) to wide laptops; below 1024 px the main navigation collapses into a Menu button. The logo is shown from `frontend/public/logo-light.jpg` and `logo-dark.jpg` (trimmed copies of `src/logo2.jpeg` and `src/logo1.jpeg`).

## How the adaptive engine works

* Every answer updates a per-`(user, course, concept_tag)` **mastery probability** with BKT (`P_INIT .30, P_LEARN .15, P_SLIP .10, P_GUESS .20`). Using a hint, answering in <2 s, or an easy question weaken the evidence of knowing; correct hard answers strengthen it.
* **Quizzes are adaptive:** per concept the server serves the question tier (easy/medium/hard) that matches current mastery. Correct answers are never sent to the browser before grading.
* **< 60 % on a concept** → a personal remedial micro-lesson (explanation style rotates each round) + a timeline item are injected; practice questions on that concept are generated on request (*Practise this topic*). Personal content is stored with `owner_user_id`, so one learner's adaptation never changes the shared course or other students.
* **Diagnostic ≥ 85 %** → fast-track: an advanced challenge lesson is unlocked (with an on-request hard practice quiz) and *Skip basics* marks the easy modules complete.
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

## Content regeneration
Course editors can regenerate lesson notes, flashcards, cheat sheets, or all lesson assets from the lesson reader (`POST /api/lessons/<id>/regenerate`). Configure `GROQ_API_KEY` on the backend for richer, subject-specific lesson text; without it a structured offline scaffold is used. Quizzes are no longer part of course content: see the next section.

## On-demand adaptive quizzes, history, public sharing (release 2)

**No pre-generated quizzes.** Creating a course or syllabus makes lessons only. A module's **Attempt Quiz** button stays locked until the student completes every core lesson in that module (enforced by the API, not just the button). Pressing it builds a quiz for that student at that moment (`POST /api/modules/:id/quiz`) from the module's notes and the student's current mastery: weaker concepts get more and simpler questions, strong ones fewer and harder. An optional course diagnostic (`POST /api/courses/:id/diagnostic`) and targeted practice (`POST /api/courses/:id/practice`) are generated the same way.

**Three question formats, balanced.** Every generated quiz holds equal numbers of multiple choice, fill in the blank and match the following, interleaved. Correct multiple-choice answers are spread across A to D and never repeat back to back; match columns are never left in their original order. Fill answers ignore case/punctuation and forgive one typo in answers of 7+ letters. Logic: `app/services/quizkit.py` (formats, grading, balancing), `quizgen.py` (generation: language model when configured, otherwise a deterministic builder that works from the lesson text).

**Retry.** `POST /api/attempts/:id/retry` builds a fresh set aimed at the concepts that were missed (and avoids repeating earlier questions), returned as a new quiz that opens in the same interactive page. The result page has one Retry button.

**Saved history and downloads.** Each submission stores a frozen snapshot (questions, your answers, correct answers, explanations, weak topics). `GET /api/attempts` lists it (Profile and Dashboard show recent ones; full page `/quiz-history`), `GET /api/attempts/<course|class>/:id` reviews it, and `.../report?format=pdf|html` downloads a formatted report. Reset-progress keeps history. PDFs use `reportlab` (listed in requirements); if it is missing the same report downloads as HTML.

**Teacher sync.** Every submitted course quiz appears for the course's teachers at once: Course page > *Quiz submissions* (selected answers, score, weak topics), the teacher Dashboard (*Latest submissions*), plus a notification. Teacher quizzes show per-student results, weak topics, hardest questions and each student's latest answers.

**Public quizzes.** In the quiz builder, **Publish Publicly** creates a link `/q/<token>`. Anyone can open it, enter a name (email/ID optional), take the quiz without an account and download their own result. Takers show up in the teacher's Results. The link can be rotated or switched off at any time; public endpoints (`/api/public/...`) are rate-limited per IP and never reveal answers before submission.

**Personalisation beyond quizzes.** `/api/dashboard/personalized` (resume learning, next module, weak-topic alerts, streak, progress), `/api/dashboard/revision-feed` (flashcards, refreshers and practice for low-scoring or due topics), `/api/lessons/:id/adaptive` (step-by-step support, a revision summary, or a challenge track depending on mastery), and for teachers/admins `/api/insights/teacher` and `/api/insights/students/:id` (class-wide weak topics, at-risk students, mastery profiles, quiz engagement).

**Upgrading an existing database.** New columns/tables are added automatically at start-up (`app/schema.py`, additive and idempotent) and are also provided as Alembic migration `0004`. Quizzes that were pre-generated by older versions are no longer served; students' past attempts remain in their history.
