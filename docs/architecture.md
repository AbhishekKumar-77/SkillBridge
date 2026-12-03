# SkillBridge — Architecture & ER Diagrams

## System Architecture

```mermaid
flowchart LR
    U["Government Officer / Manager"] -->|"Bootstrap 5 + Three.js + GSAP"| V["Django Views (Thin)"]
    V --> S1["assessments/services.py\n(Gap Engine)"]
    V --> S2["recommender/services.py\n(TF-IDF + Gap Scoring)"]
    V --> S3["quizzes/services.py\n(AI Quiz Generator & Feedback Loop)"]
    V --> S4["dashboard/services.py\n(Analytics & Heatmap)"]
    S3 -->|"HTTPS JSON Prompt"| C["Anthropic Claude API"]
    S3 -->|"Fallback if no key"| OB["Offline Question Bank"]
    S1 & S2 & S3 & S4 --> ORM["Django ORM (SQLite / PostgreSQL)"]
    V --> API["DRF JSON API\n(/api/gaps, /api/recommendations, /api/quizzes)"]
```

## Entity-Relationship Diagram

```mermaid
erDiagram
    User }o--|| Role : "has job_role"
    Role ||--o{ RoleCompetency : "requires"
    Competency ||--o{ RoleCompetency : "mapped to"
    User ||--o{ UserCompetencyLevel : "holds"
    Competency ||--o{ UserCompetencyLevel : "measured in"
    User ||--o{ LevelHistory : "logs"
    Competency ||--o{ LevelHistory : "tracks"
    Course ||--o{ CourseCompetency : "covers"
    Competency ||--o{ CourseCompetency : "tagged on"
    User ||--o{ Enrollment : "enrolls"
    Course ||--o{ Enrollment : "taken by"
    Competency ||--o{ Quiz : "assesses"
    Course ||--o{ Quiz : "optional"
    Quiz ||--o{ Question : "contains"
    Question ||--o{ Option : "has 4"
    User ||--o{ QuizAttempt : "takes"
    Quiz ||--o{ QuizAttempt : "attempted in"
    QuizAttempt ||--o{ AttemptAnswer : "records"
    Question ||--o{ AttemptAnswer : "answered"
    Option ||--o{ AttemptAnswer : "selected"
```
