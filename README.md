# 🌱 Math Learning Site

> A Django-powered math education platform with gamified learning, curriculum management, and an interactive Garden Dashboard.

---

## 📚 Table of Contents

- [Overview](#overview)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Admin Login](#admin-login)
- [Curriculum Setup](#curriculum-setup)
- [Gamification API](#gamification-api)
- [One-Liner Reset](#one-liner-reset)

---

## Overview

Math Learning Site is an interactive platform for students to practice math standards by grade level. It includes:

- 📖 Standards-aligned curriculum (Grades, Domains, Standards, Topics)
- 🧠 Practice questions linked to math standards
- 🌿 A gamified **Garden Dashboard** that grows as students master skills
- 🏅 Badges, streaks, and progress tracking

---

## Tech Stack

- **Backend:** Python 3.11+, Django
- **Data Import:** XLSX / PDF curriculum parsers
- **Gamification:** REST API (JSON)
- **Frontend Integration:** `fetch()`, Axios, or HTMX

---

## Getting Started

### Prerequisites

- Python 3.11.x (avoid preview builds like 3.13)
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

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

# macOS/Linux:
source .venv/bin/activate

# 2. (Optional) Full database reset
python manage.py flush        # type 'yes' when prompted

# 3. Run migrations
python manage.py makemigrations
python manage.py migrate

# 4. (Optional) Create an admin user
python manage.py createsuperuser

# 5. Start the development server
python manage.py runserver
# → Open http://127.0.0.1:8000/
```

---

## Admin Login

Use these credentials for the current shared admin account:

- Admin URL: `http://127.0.0.1:8000/admin/`
- Username: `admin`
- Password: `admin`

---

## Curriculum Setup

Math Learning Site supports two import methods: **XLSX** (recommended) and **PDF**.

### Option A — Import from XLSX (Recommended)

Place `Math_Content.xlsx` in the repo root, then run:

```bash
python manage.py import_xlsx_curriculum --xlsx Math_Content.xlsx --prune-standards
```

> `--prune-standards` removes standards/domains for grades no longer present in the sheet. Safe to re-run — it updates existing rows and adds new ones.

---

### Option B — Import from PDF

Run the following commands in order:

```bash
# 1. Import Grades, Domains, and Standards from curriculum PDF
python manage.py import_pdf_curriculum

# 2. Fix domain sort order per grade
python manage.py set_domain_order

# 3. Import Topics linked to Standards
#    Uses: fixtures/grade3_math_topics.json + topics_map.json
python manage.py import_topics

# 4. (Optional) Import practice questions from a PDF
python manage.py import_pdf_practice fixtures/multiplication_grade3.pdf \
  --skillset "Grade 3 Multiplication Practice (PDF Import)" \
  --standard "Multiplication and division within 100"
```

### Data Flow

```
Curriculum.txt       → Grades, Domains, Standards
set_domain_order     → Fixes Domain sort order by grade
grade3_math_topics.json + topics_map.json → Topics linked to Standards
PDFs                 → Practice Questions linked to Standards
```

---

## Gamification API

All endpoints require the user to be **logged in** (session-based).

All responses follow this format:

```json
{
  "status": "success",
  "data": { ... }
}
```

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/gamification/dashboard/` | Full gamification data (plants, streaks, badges, garden health) |
| `POST` | `/gamification/streak/` | Update login streak (trigger on login or page load) |
| `POST` | `/gamification/progress/` | Track skill mastery and update plant growth |
| `GET` | `/gamification/badges/` | List all unlocked badges for the user |
| `GET` | `/gamification/garden/` | All plants and their current growth stages |
| `GET` | `/gamification/categories/` | All categories the user can progress in |

---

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

### Example: POST Progress

```json
// Request body
{
  "category": "fractions",
  "skill_mastered": true
}

// Response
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

---

### Frontend Integration Tips

- Match category **slugs** from `/gamification/categories/` to progress data
- Visualize plants using `growth_stage` values
- Display streak count and badges with icons
- Show `health_score` and `visual_theme` from the garden endpoint
- Use `fetch()`, Axios, or HTMX to hit the API

---

## One-Liner Reset

Full database flush and reimport (PDF method):

```bash
python manage.py flush && \
python manage.py makemigrations && \
python manage.py migrate && \
python manage.py import_pdf_curriculum && \
python manage.py set_domain_order && \
python manage.py import_topics && \
python manage.py runserver
```

---

*Built with 💚 for math learners everywhere.*
