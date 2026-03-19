# Developer Hand-off

Prepared: March 18, 2026
Repository: `MathLearningSite`
Working branch at time of handoff: `main`

## 1. Project Overview

This is a Django-based math learning platform with role-based experiences for students, teachers, parents, and admins. The main product areas in the current codebase are:

- curriculum browsing by grade/domain/standard/topic
- practice question sets
- assessments/tests
- teacher, student, and parent portals
- gamification/progress tracking
- email-based verification and teacher approval flows

The immediate feature area worked on most recently was teacher onboarding and portal flow.

## 2. Purpose

The project is intended to provide a structured math-learning experience where students practice standards-aligned content, teachers monitor progress, parents can view linked student progress, and the platform tracks mastery/gamification over time.

## 3. Work Completed

The following work is now in the codebase:

- Added `TeacherInformation` and `TeacherStudentInformation` models in `core/models.py`.
- Added `TeacherInformationForm` and `TeacherStudentInformationForm` in `core/forms.py`.
- Added a first-login onboarding route for teachers: `portals:teacher_onboarding`.
- Added `teacher_onboarding_required()` guard logic in `portals/views.py`.
- Updated teacher login redirect logic in `core/views_auth.py` so teachers without completed onboarding are sent to onboarding instead of the dashboard.
- Added/used `teacher_onboarding_seen` on `core.User` to track whether the onboarding flow has been completed.
- Updated `teacher_dashboard()` to redirect incomplete teacher accounts back to onboarding.
- Added the new onboarding template at `portals/templates/portals/teacher_onboarding.html`.
- Added test coverage for the new login redirect and onboarding POST flow in:
  - `core/tests.py`
  - `portals/tests.py`
- Resolved the assessment merge conflicts in:
  - `assessments/models.py`
  - `assessments/templates/assessments/test_list.html`
- There are also staged changes in practice-related files:
  - `practice/templates/practice/skillset_list.html` now shows score-based progress rather than answered-question completion.
  - `practice/utils.py` removes the `is_superuser` fallback from privileged/admin checks and now relies on the explicit `role` field.

## 4. Work Still in Progress

There are no known open merge conflicts in the current source tree. Remaining follow-up work is mostly product/QA work:

- Manually verify the teacher onboarding flow in the browser after deployment.
- Confirm the `TeacherStudentInformation` naming is the long-term model name the team wants to keep.
- Review whether the practice-related changes should stay bundled with the onboarding work or be split later.

## 5. Next Steps

Suggested order for the next programmer:

1. Manually test these flows in the browser:
   - teacher signup/login
   - first teacher login redirect to onboarding
   - onboarding form submission
   - teacher dashboard access after onboarding
   - student/parent login routing
2. Decide whether `TeacherStudentInformation` should remain the model/form name or be renamed in a future migration for clarity.
3. Confirm the `teacher_onboarding_seen` behavior matches the intended product flow.
4. Review the practice-related changes and keep them if they are part of the same release scope.

## 6. File Locations

Most relevant files for the recent work:

- `core/models.py`
- `core/forms.py`
- `core/views_auth.py`
- `core/tests.py`
- `portals/views.py`
- `portals/urls.py`
- `portals/tests.py`
- `portals/templates/portals/teacher_onboarding.html`

Other recently changed files to review:

- `practice/templates/practice/skillset_list.html`
- `practice/utils.py`

Project configuration/setup files:

- `README.md`
- `.env.example`
- `math_learning/settings.py`
- `manage.py`

## 7. Known Issues

- The onboarding flow currently stores one `TeacherStudentInformation` record as a `OneToOneField` to the teacher user, which may or may not match the long-term product design.
- The naming split between `TeacherInformation` and `TeacherStudentInformation` is functional, but it may be worth renaming later if the team wants a cleaner domain model.
- The practice permission changes in `practice/utils.py` remove `is_superuser` as an override and now depend on the explicit role field.

## 8. Setup Instructions

From the repo root:

1. Create a virtual environment:
   - `python3 -m venv .venv`
2. Activate it:
   - macOS/Linux: `source .venv/bin/activate`
3. Install dependencies:
   - `pip install -r requirements.txt`
4. Create `.env` from `.env.example` and fill in email credentials if email flows need to be tested.
5. Run migrations:
   - `python manage.py makemigrations`
   - `python manage.py migrate`
6. Start the dev server:
   - `python manage.py runserver`

If local data becomes unreliable during local development, rebuild the SQLite database locally before continuing.

## 9. Environment Notes

- Framework: Django 5.x
- Database: SQLite (`db.sqlite3`)
- Settings file: `math_learning/settings.py`
- Local env loader reads `.env` automatically from repo root.
- Email settings are expected through environment variables; `.env.example` currently includes:
  - `EMAIL_HOST`
  - `EMAIL_PORT`
  - `EMAIL_USE_TLS`
  - `EMAIL_HOST_USER`
  - `EMAIL_HOST_PASSWORD`
  - `DEFAULT_FROM_EMAIL`
  - `TEACHER_APPROVAL_EMAIL`
- `TEACHER_SIGNUP_CODE` is configured in `math_learning/settings.py` with a default fallback of `FLM-Teacher-2026`.
- In debug/local mode, password reset may fall back to file-based email output if SMTP credentials are missing.

## 10. Current Working Tree Snapshot

At handoff time, the onboarding work is merged into the main source tree and the targeted Django test suites for `core`, `portals`, and `assessments` are passing locally.

## 11. Summary

The newest meaningful feature work is a teacher first-login onboarding flow that collects teacher details and one student profile before allowing dashboard access. That implementation now lives in `core` and `portals`, and the related assessment page conflicts were resolved during the same pass.

The main priority for the next developer is to do browser-level QA on the teacher onboarding flow, confirm the data model naming is acceptable, and then continue from a clean mainline state.
