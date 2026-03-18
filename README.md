# Math Learning Site

> A Django-powered math education platform with curriculum management, practice, testing, and a gamified garden dashboard.

---

## Table of Contents

- [Overview](#overview)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Admin Login](#admin-login)
- [Curriculum Setup](#curriculum-setup)
- [Database Reset](#database-reset)
- [Gamification API](#gamification-api)

---

## Overview

Math Learning Site is an interactive platform for students to practice math by grade level. It includes:

- standards-aligned curriculum content
- lessons, topics, practice questions, and tests
- a gamified garden/tree dashboard that reflects progress
- streaks, badges, and user progress tracking

---

## Tech Stack

- **Backend:** Python, Django
- **Database:** SQLite for local development
- **Data import:** XLSX workbook importer, plus legacy PDF/bootstrap import commands
- **Frontend integration:** server-rendered Django templates plus JSON endpoints

---

## Getting Started

### Prerequisites

- Python 3.11.x for local development
- pip

```bash
# Install dependencies
pip install -r requirements.txt

# If PDF parsing support is missing
pip install PyPDF2
```

### Fresh Setup

```bash
# 1. Create and activate a virtual environment
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate

# 2. Run migrations
python manage.py migrate

# 3. (Optional) Create an admin user
python manage.py createsuperuser

# 4. Start the development server
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

---

## Admin Login

Use these credentials for the current shared admin account:

- Admin URL: `http://127.0.0.1:8000/admin/`
- Username: `admin`
- Password: `admin`

---

## Curriculum Setup

Math Learning Site currently supports two curriculum import paths:

- **XLSX workbook import:** recommended for bulk lesson/question updates
- **PDF import:** legacy/bootstrap flow used to stand up the original curriculum structure

### Current source-of-truth workflow

There is **no direct Google Sheets sync** in this repo. The current importer reads a local `.xlsx` workbook.

If lesson content is still being drafted in Google Sheets, export it to `.xlsx` first, then run the workbook importer.

The parser/importer is the Django management command itself:

```bash
python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx
```

If you omit `--xlsx`, the command recursively searches the project for a workbook. You can also point it at specific folders:

```bash
python manage.py import_xlsx_curriculum --search-root .
python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx --include-old-sheets
```

### Safe update path for a database that already has users and progress

Use this workflow when you want to update curriculum content **without resetting** users, lesson progress, skill progress, streaks, badges, or test history.

1. Back up the current database first.
2. Run schema migrations if code changed:

   ```bash
   python manage.py migrate
   ```

3. Export the latest workbook to `.xlsx` and place it in the repo root, or pass the file path explicitly.
4. Run the importer **without any prune flags**:

   ```bash
   python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx
   ```

This non-pruning mode is the safest update path:

- updates existing imported rows when the importer finds the same logical record
- adds new standards, lessons, skill sets, tests, and questions
- preserves existing users and user-linked progress rows
- preserves existing curriculum rows that are not present in the workbook

### Default command for a shared database

If you are updating a database that already has real users and progress, this is the safest default command path:

```bash
python manage.py migrate
python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx
```

Use prune flags only when you intentionally want to remove stale curriculum content and you have already tested the effect on a backup or a copied database.

### Important note about how updates are matched

The importer does not use immutable content IDs yet. It matches existing content by:

- lessons: `(standard, lesson_title)`
- practice questions: `(skill_set, order)`
- assessment questions: `(test, prompt text)`

That means renaming a lesson title or renumbering questions can create new rows instead of updating the old ones. This is another reason to avoid prune flags until the impact is reviewed.

### What each prune flag does

Prune flags are **not** the same as a full database reset, but they can still delete user-linked data through normal Django cascades.

```bash
# safest: additive/update only
python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx

# delete lesson rows missing from the workbook for imported standards
python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx --prune-lessons

# delete missing practice/test question rows for imported standards
python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx --prune-questions

# delete standards/domains missing from workbook for grades included in workbook
python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx --prune-standards

# shorthand for prune-lessons + prune-questions
python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx --prune
```

Risk profile:

- `--prune-lessons`
  - deletes `Lesson` rows missing from the workbook
  - also deletes related `UserLessonProgress` rows for those lessons
- `--prune-questions`
  - deletes missing `PracticeQuestion` and assessment `Question` rows
  - can also delete linked practice attempts and test answers for those deleted questions
- `--prune-standards`
  - deletes stale `Standard` and empty `Domain` rows for grades present in the workbook
  - can cascade into lesson deletion, which can remove user lesson progress tied to those lessons
- `--prune`
  - is shorthand for `--prune-lessons` plus `--prune-questions`
  - does not delete stale `SkillSet` or `Test` rows by itself

If the goal is "update content without touching user data," do **not** use prune flags on a shared database until you have taken a backup and tested the result on a copy first.

### Legacy PDF/bootstrap import path

This path is still documented because it was used for the initial curriculum bootstrap, but it is **not** the preferred workflow for ongoing updates.

```bash
# 1. Import Grades, Domains, and Standards from curriculum PDF/text export
python manage.py import_pdf_curriculum

# 2. Fix domain sort order per grade
python manage.py set_domain_order

# 3. Import Topics linked to Standards
#    Uses: fixtures/grade3_math_topics.json + fixtures/topics_map.json
python manage.py import_topics

# 4. (Optional) Import practice questions from a PDF
python manage.py import_pdf_practice fixtures/multiplication_grade3.pdf \
  --skillset "Grade 3 Multiplication Practice (PDF Import)" \
  --standard-code 3.01.01
```

Legacy data flow:

```text
Curriculum.txt       -> Grades, Domains, Standards
set_domain_order     -> Fixes domain sort order by grade
grade3_math_topics.json + topics_map.json -> Topics linked to Standards
PDFs                 -> Practice Questions linked to Standards
```

### Better long-term way to add lessons and questions

The workbook/parser approach was useful for the initial bulk import across all grades, but it should not be the long-term source of truth.

Recommended future direction:

1. Move lesson/question authoring into the app itself
   - Django admin or a dedicated internal content-management UI
   - direct create/edit flows for `Lesson`, `SkillSet`, `PracticeQuestion`, `Test`, and `Question`
2. Add stable content identifiers
   - lesson/question IDs that survive title edits and reordering
   - avoids accidental duplicates during updates
3. Add draft/review/publish workflow
   - authors can edit safely without exposing unfinished content immediately
4. Keep bulk import only for one-time migrations/backfills
   - use the parser to bootstrap legacy content
   - avoid depending on Google Sheets exports for routine maintenance

If bulk loading is still needed later, a versioned JSON/CSV import format with stable IDs would be a much safer long-term import layer than continuing to depend on a manually exported spreadsheet.

---

## Database Reset

Only use this on a disposable local database. Do **not** use it on any environment where you want to preserve users, progress, streaks, badges, attempts, or tests.

Full database flush and reimport (legacy PDF/bootstrap method):

```bash
python manage.py flush
python manage.py migrate
python manage.py import_pdf_curriculum
python manage.py set_domain_order
python manage.py import_topics
python manage.py runserver
```

For a shared/local database that already contains real users and progress, use the non-pruning workbook import flow above instead of resetting the database.

---

## Gamification API

All endpoints require the user to be logged in (session-based).

All responses follow this shape:

```json
{
  "status": "success",
  "data": {}
}
```

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/gamification/dashboard/` | Full gamification data |
| `POST` | `/gamification/streak/` | Update login streak |
| `POST` | `/gamification/progress/` | Track mastery/progress |
| `GET` | `/gamification/badges/` | List unlocked badges |
| `GET` | `/gamification/garden/` | Garden/plant state |
| `GET` | `/gamification/categories/` | Progress categories |

### Example: Dashboard Response

```json
{
  "status": "success",
  "data": {
    "plants": [
      { "category": "fractions", "growth_stage": "budding" }
    ],
    "streaks": {
      "current_streak": 5,
      "longest_streak": 12
    },
    "badges": [
      { "badge_type": "first_login", "unlocked_on": "2025-07-30T15:00:00Z" }
    ],
    "garden": {
      "health_score": 87,
      "visual_theme": "spring"
    }
  }
}
```

### Example: Progress POST

```json
{
  "category": "fractions",
  "skill_mastered": true
}
```

```json
{
  "status": "success",
  "data": {
    "updated_progress": {
      "category": "fractions",
      "percent_complete": 40.0,
      "skills_mastered": 2
    },
    "new_stage": "budding"
  }
}
```

### Plant Growth Stages

| Stage | Description |
|-------|-------------|
| `seedling` | Just started |
| `budding` | Making progress |
| `bloomed` | Skill fully mastered |

### Frontend Integration Tips

- match category slugs from `/gamification/categories/` to progress data
- visualize plants using `growth_stage`
- display streak count and badges
- use `health_score` and `visual_theme` from the garden payload
- use `fetch()`, Axios, or HTMX as needed

---

Built for math learners everywhere.
