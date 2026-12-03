# SkillBridge — AI Competency Gap, Job Matching, iGOT Karmayogi & Automated Quiz Platform

**Topic:** *An AI-Enabled Learning Platform for Competency Gap Analysis, Personalized Training Recommendation via iGOT Karmayogi, and Automated Quiz Generation Using Django Framework.*

SkillBridge unites **Recruiters / Managers** and **Employees / Job Seekers** in one closed-loop AI career & learning platform:

1. **Dual-Portal Smart Auth:** Register or sign in via one login page (`/accounts/login/`) — **Manager / Recruiter** accounts route to the Recruiter & Analytics Hub, while **Employee / Job Seeker** accounts route to the Seeker & Study Hub.
2. **Tech & Non-Tech Job Postings:** Recruiters/Managers post jobs with Tech/Non-Tech category, required skills (level 1–5), and a closing deadline (with live *"Closing in X days"* countdown).
3. **AI Skill Match & Gap Analysis:** Employees/Job Seekers maintain their skills (`/jobs/my-skills/`) and match against any open job to see **Skills You Have**, **Needs Improvement**, and **Skills Missing**, plus **Radar/Bar/Trend** Gap Reports (`/assessments/gaps/`).
4. **Day-Wise AI Study Plan & Notes + iGOT Karmayogi:** Enter how many days you have to prepare; AI builds a topic-wise daily schedule paired with TF-IDF recommended **iGOT Karmayogi** courses and generates structured **AI Study Notes**.
5. **Automated Topic Quiz & Feedback Loop:** Completing a day's study notes automatically generates a targeted AI quiz (via Anthropic Claude API with offline fallback). Passing the quiz updates `UserCompetencyLevel` + `LevelHistory`, shrinks gaps, and increases your live **Job Match %**.

> **Note on iGOT Karmayogi Integration:** iGOT Karmayogi does not expose a public student API. SkillBridge uses a curated, seeded catalog of realistic iGOT Karmayogi courses (`seed/seed_data.json`) and links directly out to `https://igotkarmayogi.gov.in/`.

## Architecture & ER Diagram
See [docs/architecture.md](docs/architecture.md) for full Mermaid Architecture and ER diagrams.

## Quick Start

```powershell
# 1. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Configure environment
copy .env.example .env
# (Optional) Add ANTHROPIC_API_KEY in .env; full offline fallbacks work without it.

# 3. Run migrations & seed demo data
python manage.py makemigrations
python manage.py migrate
python manage.py seed_demo

# 4. Run unit tests
python manage.py test tests

# 5. Start the development server
python manage.py runserver
```

## Demo Logins

| Portal Role | Username | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Employee / Job Seeker** | `learner` | `Demo@1234` | My Skills, Job Matching, Day-Wise Study Plans, AI Notes, Quizzes, Gap Report |
| **Employee / Job Seeker (IT)** | `learner_it` | `Demo@1234` | IT & e-Governance Nodal Officer profile |
| **Manager / Recruiter** | `manager` | `Demo@1234` | Post Tech/Non-Tech Jobs, Manage Jobs & Candidate Match, Team Heatmap, CSV Export, Quiz Approval |
| **Admin** | `admin_user` | `Demo@1234` | Full Django Admin (`/admin/`) + Manager/Recruiter features |

## Key URLs
- `/` — 3D Neural Network Hero & End-to-End Loop
- `/accounts/login/` & `/accounts/register/` — Smart Role-Routed Auth (Seeker vs. Recruiter)
- `/jobs/` — Browse Tech & Non-Tech Openings with Live Match % & Closing Countdown
- `/jobs/<id>/` — AI Skill Match Breakdown & Day-Wise Study Plan Generator
- `/jobs/my-skills/` — Update Your Tech & Non-Tech Skill Levels (0–5)
- `/jobs/plans/` & `/jobs/plans/day/<id>/` — Topic-Wise Study Roadmap, AI Study Notes & Topic Quiz Trigger
- `/jobs/post/` & `/jobs/manage/` — Recruiter / Manager Job Posting & Candidate Readiness
- `/dashboard/learner/` & `/dashboard/manager/` — Employee/Seeker & Manager/Recruiter Dashboards
- `/assessments/wizard/` & `/assessments/gaps/` — Self-Assessment & Chart.js Gap Report
- `/courses/` & `/recommendations/` — Searchable iGOT Course Catalog & TF-IDF Recommendations
- `/quizzes/` & `/quizzes/approval/` — Adaptive AI Quizzes & Manager Approval Queue
- `/api/gaps/`, `/api/recommendations/`, `/api/quizzes/` — DRF JSON API
