# Adeptiq adaptive update — 7 December 2026

## What was added

### Teacher-created quizzes now feed the adaptive engine
When a signed-in student submits a teacher-created classroom quiz, Adeptiq now looks for a classroom course linked to that quiz's subject and class. If one exists, the submission contributes evidence to the student's existing Bayesian Knowledge Tracing (BKT) mastery records.

For every topic-tagged question, the system:
- updates the student's topic mastery using correct/incorrect evidence;
- increments topic attempt and correct-answer counts;
- schedules the next review using the existing spaced-repetition intervals;
- notifies the student that personalized mastery was updated; and
- returns an `adaptive_mastery_updates` summary with before/after mastery, quiz topic accuracy, and next review date.

The existing teacher notification and stored attempt/result snapshot remain in place. Duplicate submissions detected by the existing 10-second protection do not apply the BKT update a second time.

## Compatibility and preservation

- No existing routes, pages, themes, or features were intentionally removed.
- No database schema change or migration is required for this update.
- Existing BKT knowledge-state records are reused.
- If a matching classroom course does not exist for a teacher quiz's subject and class, grading, attempt storage, and teacher result sharing continue as before; the course-scoped mastery update is skipped.

## Verification

- `python -m compileall` passed for the backend source.
- `python -m pytest -q` could not collect tests in the packaging environment because Flask is not installed. Install dependencies from `backend/requirements.txt`, then run the test suite.
- Frontend build and live Render/PostgreSQL end-to-end testing remain to be completed before production use.
