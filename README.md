# SkillBridge — AI-Enabled Learning Platform for Competency Gap Analysis & iGOT Karmayogi

SkillBridge is a full-stack Django 5 platform built for government capacity building under **Mission Karmayogi**. It closes the loop from skill self-assessment to personalized **iGOT Karmayogi** course recommendations and automated AI quizzes that dynamically update proficiency levels.

## Core Learning Loop

`Assess Skills` &rarr; `Find Competency Gaps (Required - Current)` &rarr; `Recommend iGOT Karmayogi Courses` &rarr; `Learn` &rarr; `Take AI-Generated Quiz` &rarr; `Update Skill Level & History` &rarr; `Re-Assess`

> **Note on iGOT Karmayogi Integration:** iGOT Karmayogi does not expose a public student API. SkillBridge uses a curated, seeded catalog of realistic iGOT Karmayogi courses (`seed/seed_data.json`) and links directly out to `https://igotkarmayogi.gov.in/`.

## Tech Stack
- **Backend:** Python 3.12, Django 5.1, Django REST Framework, Django ORM (SQLite by default, PostgreSQL-ready via `.env`)
- **AI & ML:** Anthropic Claude API (`quizzes/services.py`, with automatic offline question bank fallback), `scikit-learn` TF-IDF + cosine similarity (`recommender/services.py`)
- **Frontend:** Django Templates, Bootstrap 5, Chart.js, Three.js, GSAP + ScrollTrigger, Vanilla-Tilt.js

## Architecture & ER Diagram
See [docs/architecture.md](docs/architecture.md) for full Mermaid Architecture and ER diagrams.

## Quick Start

```powershell
# 1. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Configure environment
copy .env.example .env
# (Optional) Add ANTHROPIC_API_KEY in .env; works offline without it.

# 3. Run migrations & seed demo data
python manage.py migrate
python manage.py seed_demo

# 4. Run unit tests
python manage.py test tests

# 5. Start the development server
python manage.py runserver
```

## Demo Logins

| Role | Username | Password | Access |
| :--- | :--- | :--- | :--- |
| **Learner** | `learner` | `Demo@1234` | Wizard, Gap Report, Recommendations, Learning Path, Quizzes, Learner Dashboard |
| **Learner (IT)** | `learner_it` | `Demo@1234` | IT & e-Governance Nodal Officer profile |
| **Manager** | `manager` | `Demo@1234` | Team Heatmap, Department Analytics, CSV Export, Quiz Approval Queue |
| **Admin** | `admin_user` | `Demo@1234` | Full Django Admin (`/admin/`) + Manager features |

## Key URLs
- `/` — 3D Neural Network Hero & Learning Loop
- `/dashboard/learner/` — Learner Dashboard (Readiness, Top 3 Gaps, Badges, Notifications)
- `/dashboard/manager/` — Manager Analytics Heatmap & CSV Export
- `/assessments/wizard/` — Step-by-Step Self-Assessment Wizard
- `/assessments/gaps/` — Gap Report (Radar, Bar, Progress-over-Time Line Chart)
- `/recommendations/` & `/recommendations/learning-path/` — Explainable Recommendations & Ordered Timeline
- `/courses/` — Searchable & Filterable iGOT Course Catalog
- `/quizzes/` & `/quizzes/approval/` — Adaptive AI Quizzes & Manager Approval Queue
- `/api/gaps/`, `/api/recommendations/`, `/api/quizzes/` — DRF JSON API
