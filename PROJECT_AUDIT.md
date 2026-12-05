# Adeptiq Project Audit

Generated from the real code and database models (endpoint and table lists are produced by the running app, not written by hand).
Audit date: 2026-12-03. Python 3.12 / Flask 3.1 / SQLAlchemy 2.0 / React 18 / Vite / Tailwind 3.

## 1. Architecture (as found)

| Layer | Technology | Notes |
|---|---|---|
| Frontend | React 18, Vite, Tailwind CSS 3, React Router 6, lucide-react, react-markdown | `frontend/src` (pages, components, context) |
| Backend | Flask, Flask-SQLAlchemy, Flask-JWT-Extended, Flask-CORS | app factory in `backend/app/__init__.py`, blueprints in `routes/` |
| Database | SQLite locally, PostgreSQL on Render (`DATABASE_URL`) | tables are created with `db.create_all()`; **no Alembic migrations yet** |
| AI | Groq (OpenAI-compatible, JSON mode) via `services/generator.py` | one model from `GROQ_MODEL`; offline generator when no key or on failure |
| Adaptive | Bayesian Knowledge Tracing in `services/kt.py`; rules in `services/adaptive.py` | per (user, course, concept) mastery, tiered questions, remedial / fast-track injection, spaced revision |
| Deployment | Render web service (gunicorn) + static site; `_redirects`, `vercel.json`, `wsgi.py`, `create_admin.py`, env-var admin bootstrap | |

## 2. Existing features that work (verified by the test suites listed in section 7)

- Authentication with JWT, password hashing, 5 roles, tenant isolation, forced first-login password change (enforced on the server), self-registration for independent learners.
- Courses (classroom and self-paced), modules, lessons, edit mode, progress, archive, reset, delete.
- AI Course Studio: topic or syllabus (text / JSON / PDF) to a full course pack, with offline fallback; import/export `.adeptiq.json`; share codes and public library.
- Adaptive quizzes (MCQ only): server-side grading, answers never sent before grading, BKT mastery update, remedial micro-lessons for weak concepts, fast-track after a strong diagnostic, spaced revision events.
- Dashboard (timeline, calendar, mastery), notifications, direct messages within an institution.
- Admin: tenants, users (single + CSV), batches, analytics, platform settings.
- **New in this upgrade:** academic years, classes, sections, subjects, class-subject links, teacher assignments, student placement, teacher "My classes", student "My subjects" (see section 6).
- Themes (light / dark / system), responsive layout, logo branding.

## 3. Database tables (25)

academic_years, assessments, batch_members, batches, class_subjects, courses, enrollments, knowledge_states, lesson_progress, lessons, messages, modules, notifications, question_bank, quiz_attempts, responses, school_classes, sections, settings, student_placements, subjects, teacher_assignments, tenants, timeline_events, users

New in this upgrade (no existing table was altered): `academic_years`, `school_classes`, `sections`, `subjects`, `class_subjects`, `teacher_assignments`, `student_placements`.

## 4. API endpoints (89)

**auth** (7)

- `POST` /api/auth/change-password
- `POST` /api/auth/first-login-setup
- `POST` /api/auth/login
- `POST` /api/auth/logout
- `GET` /api/auth/me
- `PATCH` /api/auth/me
- `POST` /api/auth/register

**courses** (25)

- `GET` /api/courses
- `DELETE` /api/courses/<int:cid>
- `GET` /api/courses/<int:cid>
- `PATCH` /api/courses/<int:cid>
- `GET` /api/courses/<int:cid>/analytics
- `POST` /api/courses/<int:cid>/archive
- `POST` /api/courses/<int:cid>/assignments
- `POST` /api/courses/<int:cid>/enroll
- `GET` /api/courses/<int:cid>/export
- `POST` /api/courses/<int:cid>/modules
- `POST` /api/courses/<int:cid>/reset-progress
- `POST` /api/courses/<int:cid>/share
- `POST` /api/courses/<int:cid>/skip-basics
- `POST` /api/courses/generate
- `POST` /api/courses/import
- `DELETE` /api/lessons/<int:lid>
- `GET` /api/lessons/<int:lid>
- `PATCH` /api/lessons/<int:lid>
- `POST` /api/lessons/<int:lid>/complete
- `DELETE` /api/modules/<int:mid>
- `PATCH` /api/modules/<int:mid>
- `POST` /api/modules/<int:mid>/lessons
- `POST` /api/shared/clone
- `GET` /api/shared/library
- `GET` /api/shared/lookup/<code>

**learning** (15)

- `GET` /api/assessments/<int:aid>/start
- `POST` /api/assessments/<int:aid>/submit
- `GET` /api/dashboard/activity
- `GET` /api/dashboard/calendar
- `GET` /api/dashboard/mastery
- `GET` /api/dashboard/timeline
- `GET` /api/messages
- `POST` /api/messages
- `GET` /api/messages/<int:uid>
- `GET` /api/messages/contacts
- `GET` /api/notifications
- `POST` /api/notifications/read-all
- `POST` /api/timeline
- `DELETE` /api/timeline/<int:eid>
- `POST` /api/timeline/<int:eid>/complete

**admin** (14)

- `GET` /api/admin/analytics
- `GET` /api/admin/batches
- `POST` /api/admin/batches
- `POST` /api/admin/batches/<int:bid>/members
- `GET` /api/admin/settings
- `PUT` /api/admin/settings
- `GET` /api/admin/tenants
- `POST` /api/admin/tenants
- `PATCH` /api/admin/tenants/<int:tid>
- `GET` /api/admin/users
- `POST` /api/admin/users
- `PATCH` /api/admin/users/<int:uid>
- `POST` /api/admin/users/<int:uid>/reset-password
- `POST` /api/admin/users/bulk

**college** (24)

- `GET` /api/college/classes
- `POST` /api/college/classes
- `DELETE` /api/college/classes/<int:cid>
- `GET` /api/college/classes/<int:cid>
- `PATCH` /api/college/classes/<int:cid>
- `POST` /api/college/classes/<int:cid>/sections
- `DELETE` /api/college/classes/<int:cid>/sections/<int:sid>
- `POST` /api/college/classes/<int:cid>/students
- `DELETE` /api/college/classes/<int:cid>/students/<int:uid>
- `POST` /api/college/classes/<int:cid>/subjects
- `DELETE` /api/college/classes/<int:cid>/subjects/<int:sid>
- `GET` /api/college/overview
- `GET` /api/college/people
- `GET` /api/college/subjects
- `POST` /api/college/subjects
- `DELETE` /api/college/subjects/<int:sid>
- `PATCH` /api/college/subjects/<int:sid>
- `GET` /api/college/teacher-assignments
- `POST` /api/college/teacher-assignments
- `DELETE` /api/college/teacher-assignments/<int:aid>
- `GET` /api/college/years
- `POST` /api/college/years
- `DELETE` /api/college/years/<int:yid>
- `PATCH` /api/college/years/<int:yid>

**teaching** (3)

- `GET` /api/teaching/assignments/<int:aid>/students
- `GET` /api/teaching/my-subjects
- `GET` /api/teaching/overview

**core** (1)

- `GET` /api/health

## 5. Frontend pages

Landing, Login, Register, First-login setup, Home, Dashboard, My Courses, Course player, Lesson reader, Quiz, AI Course Studio, Study Packs & Sharing, Profile, Settings, Messages, Admin Panel, **Academics (new)**, **My Classes (new)**.

## 6. Reuse decisions for the new academic structure

- `Batch` / `BatchMember` (existing) are kept and kept in sync: placing a student in a class also adds them to a batch with the class name, so "enrol a whole batch into a course" keeps working with classes.
- Users, roles, tenants, notifications and the bulk user import are reused unchanged.
- `courses` was **not** altered (adding `subject_id` needs a migration; planned with Alembic).

## 7. Tests actually run in this session

- `pytest` (backend): 17 tests, all passing. 8 original (auth, forced password change, signup, tenant rules, CSV import, adaptive loop and sharing, classroom restrictions, BKT) and 9 for the academic structure (duplicates, tenant isolation, safe deletes, move/placement rules, teacher and student scoping, overview counts).
- Real-browser end-to-end run (Playwright, real Flask API, real SQLite database seeded by `seed.py`): 21 of 21 checks passed. It covers first-login enforcement, College Admin class/subject/teacher/student management with error messages, teacher view limited to own assignments, server-side 403s, and a phone-width student page. The browser harness is **not** shipped in the project.
- UI render check at 390, 820 and 1366 px in light and dark themes for every page (no JS errors, no horizontal scrolling).

## 8. Bugs found and fixed in this audit

1. `err()` / `ok()` helpers had a parameter named `code` that clashed with the `code="PASSWORD_CHANGE_REQUIRED"` field, so the forced-password-change response crashed with a 500. Renamed the HTTP status parameter to `status`. (Found only because the backend was run for the first time; the previous 8 tests had never been executed.)
2. A real `.env` (with a Groq key) had been packed into a delivered zip. Removed; `.env` is git-ignored and not tracked in the GitHub repo.
3. `backend/app/__init__.py` in the deployed copy lacked the env-var admin bootstrap, so `ADMIN_EMAIL` / `ADMIN_PASSWORD` did nothing on Render. Fixed.

## 9. Known gaps and risks

See `IMPLEMENTATION_CHECKLIST.md` for the status of every section of the master prompt. Main risks:

- **Migrations:** `create_all()` only adds new tables. Adding columns to existing tables needs Alembic; do not edit existing models without it.
- **Quizzes** support MCQ only, with no timer, attempt limits, or teacher-authored quizzes.
- **Files:** there is no upload, storage or viewer yet.
- **Groq:** only one model is used and no usage logging, so the multi-model routing in the master prompt is not built.
- **No rate limiting** on login or AI endpoints.
- Excel (.xlsx) import needs `openpyxl`, which is not installed; CSV import works.
