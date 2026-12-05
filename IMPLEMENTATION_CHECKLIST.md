# Implementation checklist (honest status)

Status key: **Done** = built and covered by tests I ran · **Partial** = some of it exists · **Not started**.
Last updated: 2026-12-03 (end of the first upgrade session: phases 1 to 5).

## Master prompt sections

| # | Section | Status | What exists / what is missing |
|---|---|---|---|
| 1-2 | Rules, audit | Done | `PROJECT_AUDIT.md`; no existing table or feature was removed; reused Batch, users, notifications |
| 3 | Roles & permissions | Partial | 5 roles with server-side checks and tenant isolation (tested). Teachers are scoped to assignments in the new views, but they can still create any classroom course |
| 4 | Super Admin | Partial | Colleges, users, activation, analytics, platform settings. **Missing:** AI usage, API error log, system health |
| 5 | College Admin | Partial | **Done:** academic years, classes, sections, subjects, class-subject links, teacher assignments (duplicate-proof), student placement, safe deletes, overview counts, user create/CSV import. **Missing:** Excel import, CSV placement of students into classes, performance analytics |
| 6 | Teacher module | Partial | "My classes" dashboard with real counts and student lists. **Missing:** materials upload/management, AI material review, published/unpublished state |
| 7 | Syllabus generation | Partial | Topic or pasted/PDF/JSON syllabus to course structure, with offline fallback. **Missing:** verified-syllabus library, source labels (official / external / AI draft), approval workflow, external search |
| 8 | External resource extraction | Not started | |
| 9 | Notes generation | Partial | Lessons, flashcards, cheat sheet and questions per module via Groq. **Missing:** topic-by-topic generation with progress and retry, background jobs, provenance labels |
| 10 | Quiz management | Partial | Adaptive MCQ quizzes graded on the server. **Missing:** teacher-authored quizzes, other question types, timer, attempt limits, scheduling, manual marking |
| 11 | Assignments | Partial | Teachers can assign coursework to a course (shows on timelines; students submit text). **Missing:** attachments, upload, marking, feedback |
| 12 | Grades | Not started | |
| 13 | Student dashboard | Partial | Timeline, calendar, mastery, recommendations, my subjects. **Missing:** grades, study time, streaks |
| 14 | Adaptive engine | Done (core) | BKT, tiered questions, remedial and fast-track rules, spaced revision (1/3/7/14 days style). **Missing:** configurable thresholds, time-spent and preference signals |
| 15 | AI Tutor | Not started | |
| 16 | Study planner | Not started | Calendar and timeline exist; goals, exam dates and rescheduling do not |
| 17 | Revision | Partial | Revision events and per-lesson flashcards. **Missing:** dedicated revision page, mistake-based practice |
| 18 | Personalisation extras | Not started | Learning preferences, confidence, gamification, exam plans |
| 19 | Teacher analytics | Partial | Per-course student progress/mastery table. **Missing:** class and subject analytics, common mistakes |
| 20 | Groq multi-model | Not started | One configurable model with offline fallback. No routing, no usage log, no speech/safety models. Model availability must be checked with a live key |
| 21 | Files and viewers | Not started | |
| 22 | Notifications | Partial | Enrolment, assignments, teacher assignment, remedial lessons, messages. **Missing:** materials, quizzes, grades, reminders |
| 23 | Database safety | Partial | New tables only, existing data untouched. **Missing:** Alembic migrations (needed before any column change) |
| 24 | Security | Partial | Hashing, JWT, RBAC, tenant isolation, server-side first-login, input validation. **Missing:** rate limiting, file validation |
| 25 | UI/UX | Done (existing pages) | Light/dark/system theme, responsive 360 px to desktop, loading/empty/error states on the new pages |
| 26 | Reviewer demo | Partial | `seed.py` creates 5 roles plus 5 more people, a class, sections, subjects, assignments, courses. See walkthrough below |
| 27 | Automated testing | Partial | 17 backend tests + real-browser E2E (not shipped). No frontend unit tests |
| 28 | Performance | Partial | Pagination limits on lists. **Missing:** background jobs for AI generation |
| 29 | Docs | Partial | README, audit, this checklist |

## Reviewer walkthrough: what works today

| Step | Status |
|---|---|
| 1-2 Super Admin logs in, sees platform dashboard | Works (Admin Panel overview) |
| 3-9 College Admin creates class, subject, teacher, students, assigns them | Works (Admin Panel for people, Academics for the rest); tested |
| 10-11 Teacher logs in, opens assigned subject | Works (My Classes) |
| 12-13 Upload PDF / notes and publish | **Not built** |
| 14-15 Timed MCQ quiz, assignment | **Not built** (adaptive quiz exists; no timer or teacher authoring) |
| 16-17 Student logs in, sees subjects | Works (Home, My subjects) |
| 18 Open and download notes | **Not built** (course lessons can be read; no downloads) |
| 19-23 Timed quiz, results, assignments, marking, grades | **Not built** (adaptive quiz results are immediate) |
| 24 AI Tutor | **Not built** |
| 25-28 Study a topic, adaptive questions, mastery update, recommendation | Works (course lessons, quizzes, dashboard) |
| 29 Teacher sees class analytics | Partial (per-course student table) |

## Suggested next phases (in this order)

1. **Alembic + subject-course link + materials and file upload/viewers** (phases 2, 8). Everything below depends on files and on linking courses to subjects.
2. **Quizzes (types, timer, scheduling), assignments with files, grades** (phase 9). This closes most of the reviewer walkthrough.
3. **Syllabus provenance + notes generation jobs + Groq routing and usage log** (phases 10, 12).
4. **AI Tutor, study planner, revision page** (phases 14, 15).
5. **Analytics, notifications, rate limiting, gamification** (phases 16, 18).
6. External resource extraction last: it is the riskiest (copyright, robots.txt, reliability).
