# SkillBridge — Architecture & ER Diagrams

## System Architecture

```mermaid
flowchart LR
    R["Manager / Recruiter"] -->|"Post Tech/Non-Tech Jobs\n+ Required Skills + Closing Date"| J["apps/jobs (JobPosting)"]
    U["Employee / Job Seeker"] -->|"Dual-Portal Login\n+ My Skills Profile"| J
    J -->|"compute_job_match()"| JM["Matched vs. Missing Skill Gap Engine\n(assessments/services.py)"]
    JM -->|"TF-IDF + Gap Scoring"| REC["iGOT Karmayogi Recommender\n(recommender/services.py)"]
    JM -->|"User Enters N Days"| SP["Day-Wise AI Study Plan\n& AI Study Notes (jobs/services.py)"]
    SP -->|"Complete Notes -> Auto Quiz"| Q["AI Quiz Generator & Feedback Loop\n(quizzes/services.py)"]
    Q -->|"Claude API / Offline Bank"| ORM["Django ORM (SQLite / PostgreSQL)"]
    Q -->|"Updates Skill Level & History"| JM
    ORM --> API["DRF JSON API\n(/api/gaps, /api/recommendations, /api/quizzes)"]
```

## Entity-Relationship Diagram

```mermaid
erDiagram
    User }o--|| Role : "optional job_role"
    User ||--o{ JobPosting : "posts (Manager/Recruiter)"
    JobPosting ||--o{ JobSkillRequirement : "requires"
    Competency ||--o{ JobSkillRequirement : "required in"
    Role ||--o{ RoleCompetency : "requires"
    Competency ||--o{ RoleCompetency : "mapped to"
    User ||--o{ UserCompetencyLevel : "holds"
    Competency ||--o{ UserCompetencyLevel : "measured in"
    User ||--o{ LevelHistory : "logs"
    User ||--o{ StudyPlan : "creates"
    JobPosting ||--o{ StudyPlan : "targets"
    StudyPlan ||--o{ StudyPlanDay : "schedules"
    Competency ||--o{ StudyPlanDay : "focuses on"
    Course ||--o{ StudyPlanDay : "paired iGOT course"
    Quiz ||--o{ StudyPlanDay : "linked verification quiz"
    Course ||--o{ CourseCompetency : "covers"
    User ||--o{ Enrollment : "enrolls"
    Quiz ||--o{ Question : "contains"
    Question ||--o{ Option : "has 4"
    User ||--o{ QuizAttempt : "takes"
    QuizAttempt ||--o{ AttemptAnswer : "records"
```
