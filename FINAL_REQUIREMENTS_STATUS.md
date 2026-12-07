# Adeptiq - implementation status for submission

This package is based on the latest uploaded Adeptiq project archive.

## Included in this package
- Existing Flask backend and React frontend source.
- Lesson reader currently has a single `Retry` action; the separate `Regenerate notes` and `Regenerate all content` actions are not present in this version.
- Existing backend quiz grading and knowledge-state/adaptive logic are retained.

## Important: requested quiz changes are NOT fully implemented or verified in this package
The following requested changes still require implementation and end-to-end testing before they can be claimed in a project demonstration:
- On-demand AI question generation for each question on Start/Next, with Retry-only UI on generation failure and no fallback questions.
- One-minute per-question timer and persisted in-progress quiz sessions/resume behavior.
- Module quiz capped at 10 questions, MTE at 25 questions unlocked at 50% course completion, and ETE at 25 questions unlocked at 100% completion.
- Accurate handling of unanswered/timed-out questions and duplicate submission protection across retries/refreshes.
- Verification that recent-performance weighting, topic mastery, adaptive difficulty, and personalized material recommendations work correctly end-to-end.

## Build/test note
- Python source syntax compilation was run successfully for the backend files.
- Frontend production build was not verified in this environment (`vite` executable was unavailable in the extracted dependencies).
- No live Render/PostgreSQL integration test was run.

Do not treat this archive as a fully tested release until the outstanding items above are implemented and tested against a backup/staging database. Existing production database records should not be reset or dropped.

## Added: teacher study materials + manual/AI quizzes per class and subject
Implemented in code (backend routes, models, migration 0003, frontend pages, tests in `backend/tests/test_teaching_content.py`). See README section "Teacher study materials and quizzes".

Verification status (be honest in your demo/viva):
- Backend Python compiles; frontend JSX parses and all local imports resolve (esbuild bundle check).
- The new pytest file was written but NOT executed in the authoring environment (no Flask/SQLAlchemy and no network there). Run `cd backend && python -m pytest -q` first; fix anything it reports.
- `npm run build` and a click-through (teacher adds material, creates manual + AI quiz, publishes; student takes it) have not been run. Do this once locally before submitting.
- AI generation needs `GROQ_API_KEY`. Without it, the AI option reports that AI is not configured and manual quizzes still work.

## Adaptive integration update (2026-12-07)
- Teacher-created classroom quiz submissions now update the existing Bayesian Knowledge Tracing (BKT) `KnowledgeState` when a classroom course exists for the same subject and class.
- The integration uses each question's topic tag, answer correctness, and attempt timing; it updates per-topic attempts/correct counts and schedules the next review using the existing spaced-repetition intervals.
- The student receives an adaptive-mastery notification, and the quiz submission response includes `adaptive_mastery_updates` (before/after mastery, topic accuracy, and next review date).
- No database columns or tables were added; existing course-scoped knowledge-state records are reused. Existing features and UI/theme files were retained.
- If no classroom course is linked to the quiz's subject and class, the quiz is still graded and shared with the teacher as before; no course-scoped BKT state can be updated for that submission.

Verification for this update:
- Backend Python syntax compilation passed.
- Automated pytest execution is currently blocked in this environment because Flask is not installed (`ModuleNotFoundError: flask`). Install `backend/requirements.txt` in a virtual environment and rerun `python -m pytest -q` before production deployment.
- Frontend production build and live database/Render integration have not been run here.
