"""
Business logic for Job Matching, Day-Wise AI Study Planning, AI Study Notes, and Topic Quiz Trigger.
"""
import json
import logging
from dataclasses import dataclass
from typing import Optional

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from apps.assessments.models import LevelSource, UserCompetencyLevel
from apps.assessments.services import GapResult, classify_severity, record_level
from apps.competencies.models import Competency
from apps.courses.models import Course, Enrollment
from apps.quizzes.models import Quiz
from apps.quizzes.services import QuizGeneratorService, pick_adaptive_difficulty
from apps.recommender.services import CourseRecommendation, score_course_for_user
from .models import JobApplication, JobPosting, StudyPlan, StudyPlanDay

logger = logging.getLogger(__name__)


TOPIC_SYLLABUS_BANK: dict[str, list[tuple[str, str]]] = {
    "Python & Django Backend": [
        ("Django MVT Architecture, Models & ORM Queries", "Understand models, migrations, QuerySets, select_related, and avoiding N+1 queries."),
        ("Class-Based Views, Forms & CSRF Security", "Build clean thin views, custom ModelForms, validation, and authentication mixins."),
        ("Django REST Framework Serializers & APIs", "Design RESTful endpoints, permissions, pagination, and JSON validation."),
    ],
    "SQL & Database Design": [
        ("Relational Schema Normalization & Indexing", "Master 1NF-3NF, foreign keys, composite indexes, and query execution plans."),
        ("Joins, Aggregations & Window Functions", "Write analytical SQL queries with GROUP BY, CTEs, and ranking functions."),
    ],
    "REST APIs & Microservices": [
        ("REST Principles, Status Codes & Idempotency", "Design predictable resource URIs, HTTP verbs, and error handling."),
        ("API Authentication, Rate Limiting & Docs", "Secure APIs with tokens/sessions, throttling, and OpenAPI schemas."),
    ],
    "Cloud & DevOps Basics": [
        ("Linux, Docker Containers & Environment Config", "Package apps with Dockerfiles, .env secrets management, and Gunicorn."),
        ("CI/CD Pipelines, Logging & Production Hardening", "Automate test runs, static files with WhiteNoise, and HTTPS security headers."),
    ],
    "Data Analytics & Visualization": [
        ("Data Cleaning, KPI Design & TF-IDF Basics", "Transform raw operational datasets into measurable readiness metrics."),
        ("Interactive Dashboards & Chart Storytelling", "Select radar, bar, heatmap, and trend charts for decision-makers."),
    ],
    "Cybersecurity & Data Privacy": [
        ("Phishing Defense, MFA & Zero-Trust Hygiene", "Protect credentials, official devices, and e-Office access endpoints."),
        ("DPDP Act 2023 Compliance & CERT-In Reporting", "Apply data minimization, lawful consent, and incident escalation protocols."),
    ],
    "RTI & Administrative Law": [
        ("RTI Act 2005 Timelines & PIO Duties", "Master 30-day disposal, 48-hour life/liberty clause, and proactive Section 4 disclosures."),
        ("Section 8 Exemptions & First Appeal Drafting", "Apply legal exemptions accurately and write defensible appellate orders."),
    ],
    "Financial Management & GFR": [
        ("GFR 2017 Standards of Financial Propriety", "Apply Rule 21 propriety, expenditure sanctions, and budget controls."),
        ("PFMS Fund Tracking & Audit Readiness", "Monitor real-time fund utilization and prevent common CAG audit objections."),
    ],
    "Public Procurement & GeM": [
        ("GeM Portal Buying Modes & L1 Selection", "Execute direct purchase, L1 comparison, and custom bid workflows on GeM."),
        ("Contract SLA Enforcement & Vendor Evaluation", "Verify vendor eligibility, delivery milestones, and liquidated damages."),
    ],
    "Digital Literacy & e-Office": [
        ("e-File Creation, Digital Noting & e-Sign", "Transition paper files into paperless Secretariat e-Office workflows."),
    ],
    "Citizen-Centric Communication": [
        ("CPGRAMS Grievance Disposal & Empathetic Writing", "Draft clear, responsive citizen replies within prescribed service charters."),
    ],
    "Ethical Governance & Integrity": [
        ("Constitutional Morality & Conflict of Interest", "Identify ethical dilemmas and uphold impartiality in public decisions."),
    ],
    "Data-Driven Policy Analysis": [
        ("Evidence-Based Policy Briefs & Scheme KPIs", "Evaluate district/ministry metrics to prioritize interventions."),
    ],
    "Project & Time Management": [
        ("Milestone Planning, WBS & Risk Registers", "Break complex public initiatives into trackable weekly deliverables."),
    ],
    "Leadership & Team Synergy": [
        ("Delegation, Mentoring & Cross-Ministry Alignment", "Lead multidisciplinary teams toward Mission Karmayogi outcomes."),
    ],
}


@dataclass(frozen=True)
class JobSkillMatchItem:
    competency: Competency
    required_level: int
    current_level: float
    gap: float
    is_mandatory: bool
    status: str  # "MATCHED", "PARTIAL", "MISSING"
    severity: str


@dataclass(frozen=True)
class JobMatchSummary:
    job: JobPosting
    match_percent: float
    matched_skills: list[JobSkillMatchItem]
    partial_skills: list[JobSkillMatchItem]
    missing_skills: list[JobSkillMatchItem]
    all_items: list[JobSkillMatchItem]
    recommended_courses: list[CourseRecommendation]


def _recommend_courses_for_gap_map(user, gap_map: dict[int, GapResult], top_n: int = 4) -> list[CourseRecommendation]:
    courses = list(
        Course.objects.filter(is_active=True).prefetch_related("course_competencies__competency")
    )
    if not courses:
        return []
    enrollments = {e.course_id: e for e in Enrollment.objects.filter(user=user)}
    weak_gaps = [g for g in gap_map.values() if g.gap > 0]
    if weak_gaps:
        query_text = " ".join(f"{g.competency.name} {g.competency.description}" for g in weak_gaps)
    else:
        query_text = " ".join(f"{g.competency.name} {g.competency.description}" for g in gap_map.values()) or "training"

    course_texts = [f"{c.title} {c.description}" for c in courses]
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform([query_text] + course_texts)
    sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()

    recs: list[CourseRecommendation] = []
    for idx, course in enumerate(courses):
        sim_val = float(sims[idx])
        score, best_gap, reason = score_course_for_user(course, gap_map, sim_val)
        recs.append(
            CourseRecommendation(
                course=course,
                score=score,
                reason=reason,
                target_competency=best_gap.competency if best_gap else None,
                gap_value=best_gap.gap if best_gap else 0.0,
                similarity=round(sim_val, 3),
                enrollment=enrollments.get(course.id),
            )
        )
    recs.sort(key=lambda r: (-r.score, -r.gap_value, r.course.duration_hours))
    return recs[:top_n]


def compute_job_match(user, job: JobPosting) -> JobMatchSummary:
    """
    Compare a user's current competency levels against every requirement in a JobPosting.
    Classifies requirements into MATCHED (have), PARTIAL (improve), and MISSING (don't have).
    """
    reqs = list(job.requirements.select_related("competency").all())
    user_levels = {
        ul.competency_id: float(ul.current_level)
        for ul in UserCompetencyLevel.objects.filter(user=user).only("competency_id", "current_level")
    }

    matched: list[JobSkillMatchItem] = []
    partial: list[JobSkillMatchItem] = []
    missing: list[JobSkillMatchItem] = []
    all_items: list[JobSkillMatchItem] = []
    gap_map: dict[int, GapResult] = {}

    total_req = 0.0
    total_met = 0.0

    for req in reqs:
        curr = round(user_levels.get(req.competency_id, 0.0), 2)
        gap = round(max(0.0, req.required_level - curr), 2)
        total_req += req.required_level
        total_met += min(curr, float(req.required_level))

        if curr >= req.required_level:
            status = "MATCHED"
        elif curr > 0:
            status = "PARTIAL"
        else:
            status = "MISSING"

        severity = classify_severity(gap)
        item = JobSkillMatchItem(
            competency=req.competency,
            required_level=req.required_level,
            current_level=curr,
            gap=gap,
            is_mandatory=req.is_mandatory,
            status=status,
            severity=severity,
        )
        all_items.append(item)
        if status == "MATCHED":
            matched.append(item)
        elif status == "PARTIAL":
            partial.append(item)
        else:
            missing.append(item)

        gap_pct = round((gap / req.required_level) * 100.0, 1) if req.required_level > 0 else 0.0
        gap_map[req.competency_id] = GapResult(
            competency=req.competency,
            required_level=req.required_level,
            current_level=curr,
            gap=gap,
            gap_percent=gap_pct,
            severity=severity,
        )

    match_percent = round((total_met / total_req) * 100.0, 1) if total_req > 0 else 100.0
    recs = _recommend_courses_for_gap_map(user, gap_map, top_n=4)

    return JobMatchSummary(
        job=job,
        match_percent=match_percent,
        matched_skills=matched,
        partial_skills=partial,
        missing_skills=missing,
        all_items=all_items,
        recommended_courses=recs,
    )


def _best_course_for_competency(competency: Competency) -> Optional[Course]:
    return (
        Course.objects.filter(is_active=True, course_competencies__competency=competency)
        .order_by("difficulty", "duration_hours")
        .first()
    )


def _call_claude_text(prompt: str, max_tokens: int = 1600) -> Optional[str]:
    api_key = getattr(settings, "ANTHROPIC_API_KEY", "")
    if not api_key:
        return None
    try:
        import anthropic

        model = getattr(settings, "ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
        client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=0.35,
            messages=[{"role": "user", "content": prompt}],
        )
        return msg.content[0].text.strip()
    except Exception as exc:
        logger.warning("Claude call failed, using offline fallback: %s", exc)
        return None


@transaction.atomic
def generate_study_plan(user, job: JobPosting, total_days: int) -> StudyPlan:
    """
    Create a topic-wise day-by-day StudyPlan for the user's chosen number of preparation days,
    prioritizing missing & weak skills for the target JobPosting.
    """
    days_count = max(1, min(60, int(total_days)))
    match = compute_job_match(user, job)

    target_items = sorted(
        [i for i in match.all_items if i.gap > 0],
        key=lambda i: (not i.is_mandatory, -i.gap, i.competency.name),
    )
    if not target_items:
        target_items = list(match.all_items)

    if not target_items:
        # Fallback if job has no attached requirements
        default_comp = Competency.objects.first()
        if not default_comp:
            raise ValueError("No competencies available to build a study plan.")
        target_items = [
            JobSkillMatchItem(
                competency=default_comp,
                required_level=3,
                current_level=1.0,
                gap=2.0,
                is_mandatory=True,
                status="PARTIAL",
                severity="High",
            )
        ]

    # Allocate each day to a target competency round-robin weighted by gap
    allocated_schedule: list[tuple[JobSkillMatchItem, int]] = []
    n_skills = len(target_items)
    for d in range(1, days_count + 1):
        item = target_items[(d - 1) % n_skills]
        allocated_schedule.append((item, d))

    # Optionally refine topic titles via Claude API
    ai_topics: Optional[list[dict]] = None
    skill_list_str = ", ".join(
        f"{it.competency.name} (gap {it.gap})" for it in target_items
    )
    prompt = (
        f"Create a {days_count}-day topic-wise preparation plan for the job '{job.title}' ({job.get_job_type_display()}).\n"
        f"Candidate gaps: {skill_list_str}.\n"
        f"Return ONLY valid JSON list of length {days_count}: "
        '[{"day": 1, "competency": "exact competency name", "topic_title": "...", "focus_summary": "..."}]'
    )
    raw = _call_claude_text(prompt)
    if raw:
        try:
            cleaned = raw.strip("`").lstrip("json").strip()
            parsed = json.loads(cleaned)
            if isinstance(parsed, list) and len(parsed) == days_count:
                ai_topics = parsed
        except Exception:
            ai_topics = None

    plan = StudyPlan.objects.create(
        user=user,
        job=job,
        title=f"{days_count}-Day Prep Plan: {job.title}",
        total_days=days_count,
    )

    comp_lookup = {it.competency.name.lower(): it for it in target_items}
    seen_per_comp: dict[int, int] = {}

    for idx, (fallback_item, day_num) in enumerate(allocated_schedule):
        chosen_item = fallback_item
        topic_title = ""
        focus_summary = ""

        if ai_topics and idx < len(ai_topics) and isinstance(ai_topics[idx], dict):
            ai_row = ai_topics[idx]
            matched_it = comp_lookup.get(str(ai_row.get("competency", "")).lower())
            if matched_it:
                chosen_item = matched_it
            topic_title = str(ai_row.get("topic_title", "")).strip()[:230]
            focus_summary = str(ai_row.get("focus_summary", "")).strip()

        if not topic_title:
            c_name = chosen_item.competency.name
            occ = seen_per_comp.get(chosen_item.competency.id, 0)
            seen_per_comp[chosen_item.competency.id] = occ + 1
            bank = TOPIC_SYLLABUS_BANK.get(c_name)
            if bank:
                sub_title, sub_focus = bank[occ % len(bank)]
                topic_title = sub_title if occ < len(bank) else f"{sub_title} — Applied Practice"
                focus_summary = sub_focus
            else:
                topic_title = f"{c_name}: Core Concepts & Practical Mastery (Part {occ + 1})"
                focus_summary = chosen_item.competency.description

        course = _best_course_for_competency(chosen_item.competency)
        StudyPlanDay.objects.create(
            plan=plan,
            day_number=day_num,
            competency=chosen_item.competency,
            topic_title=topic_title,
            focus_summary=focus_summary,
            gap_to_close=chosen_item.gap,
            recommended_course=course,
        )

    return plan


def generate_ai_study_notes(plan_day: StudyPlanDay) -> str:
    """
    Generate structured study notes for a StudyPlanDay (Claude API with offline structured fallback).
    """
    if plan_day.notes_generated and plan_day.ai_notes:
        return plan_day.ai_notes

    job_title = plan_day.plan.job.title if plan_day.plan.job else "Target Role"
    prompt = (
        f"You are an expert mentor for Indian government capacity building & tech careers.\n"
        f"Write concise, high-impact study notes for Day {plan_day.day_number} of a prep plan for '{job_title}'.\n"
        f"Competency: {plan_day.competency.name} ({plan_day.competency.description})\n"
        f"Topic: {plan_day.topic_title}\n"
        f"Focus: {plan_day.focus_summary}\n\n"
        "Use exact section headings starting with '## ':\n"
        "## Overview\n## Key Concepts & Rules\n## Practical Scenario Example\n## Action Checklist\n## Quick Quiz Prep"
    )
    notes = _call_claude_text(prompt, max_tokens=1500)

    if not notes:
        course_hint = (
            f"Recommended iGOT Karmayogi module: {plan_day.recommended_course.title} "
            f"({plan_day.recommended_course.duration_hours} hrs)."
            if plan_day.recommended_course
            else "Review official Mission Karmayogi competency guidelines."
        )
        notes = (
            f"## Overview\n"
            f"Day {plan_day.day_number} focuses on **{plan_day.topic_title}** under the "
            f"**{plan_day.competency.name}** competency ({plan_day.competency.get_category_display()}). "
            f"Closing this gap ({plan_day.gap_to_close} levels remaining) directly raises your readiness for {job_title}.\n\n"
            f"## Key Concepts & Rules\n"
            f"- Core Competency Standard: {plan_day.competency.description}\n"
            f"- Topic Objective: {plan_day.focus_summary or 'Master foundational principles and real-world execution.'}\n"
            f"- {course_hint}\n\n"
            f"## Practical Scenario Example\n"
            f"Imagine you are handling a time-sensitive deliverable requiring {plan_day.competency.name}. "
            f"Document every step clearly, follow standard rules/architecture, validate edge cases or compliance rules, "
            f"and verify measurable outcomes before sign-off.\n\n"
            f"## Action Checklist\n"
            f"- Understand the core definitions, statutory/technical constraints, and common pitfalls.\n"
            f"- Walk through at least one hands-on example or case study on {plan_day.topic_title}.\n"
            f"- Complete the linked iGOT Karmayogi module if time permits.\n\n"
            f"## Quick Quiz Prep\n"
            f"- Know the primary standard, timeline/performance rule, and exception handling for {plan_day.competency.name}.\n"
            f"- Click 'Complete Study & Take AI Topic Quiz' below to test your retention and reduce your competency gap!"
        )

    plan_day.ai_notes = notes
    plan_day.notes_generated = True
    plan_day.save(update_fields=["ai_notes", "notes_generated"])
    return notes


def parse_notes_sections(notes_text: str) -> list[dict[str, str]]:
    """Parse '## Heading' markdown-style notes into clean structured sections for safe rendering."""
    sections: list[dict[str, str]] = []
    current_heading = "Study Notes"
    current_lines: list[str] = []

    for line in (notes_text or "").splitlines():
        if line.startswith("## "):
            if current_lines:
                sections.append({"heading": current_heading, "body": "\n".join(current_lines).strip()})
                current_lines = []
            current_heading = line[3:].strip()
        else:
            current_lines.append(line)

    if current_lines:
        sections.append({"heading": current_heading, "body": "\n".join(current_lines).strip()})
    return sections


@transaction.atomic
def complete_notes_and_create_quiz(user, plan_day: StudyPlanDay) -> Quiz:
    """
    Mark a StudyPlanDay as completed and generate an APPROVED topic-targeted AI quiz
    from the study notes so the learner can immediately validate mastery.
    """
    if not plan_day.notes_generated:
        generate_ai_study_notes(plan_day)

    plan_day.is_completed = True
    plan_day.completed_at = timezone.now()

    if plan_day.linked_quiz_id:
        plan_day.save(update_fields=["is_completed", "completed_at"])
        return plan_day.linked_quiz

    difficulty = pick_adaptive_difficulty(user, plan_day.competency)
    gen = QuizGeneratorService()
    quiz = gen.generate_quiz(
        competency=plan_day.competency,
        difficulty=difficulty,
        num_questions=3,
        context_text=f"Topic: {plan_day.topic_title}\n{plan_day.ai_notes[:1000]}",
        course=plan_day.recommended_course,
        status=Quiz.Status.APPROVED,
    )
    quiz.title = f"Day {plan_day.day_number} Check: {plan_day.topic_title[:160]}"
    quiz.save(update_fields=["title"])

    plan_day.linked_quiz = quiz
    plan_day.save(update_fields=["is_completed", "completed_at", "linked_quiz"])
    return quiz


RESUME_KEYWORD_MAP: dict[str, list[str]] = {
    "Python & Django Backend": ["python", "django", "orm", "flask", "fastapi", "backend"],
    "SQL & Database Design": ["sql", "postgresql", "mysql", "sqlite", "database", "queries", "schema"],
    "REST APIs & Microservices": ["rest", "api", "drf", "json", "microservices", "swagger", "http"],
    "Cloud & DevOps Basics": ["docker", "cloud", "aws", "azure", "linux", "ci/cd", "git", "kubernetes"],
    "Data Analytics & Visualization": ["analytics", "pandas", "scikit", "numpy", "chart", "dashboard", "excel", "bi"],
    "Cybersecurity & Data Privacy": ["security", "cyber", "dpdp", "phishing", "owasp", "mfa", "encryption"],
    "RTI & Administrative Law": ["rti", "administrative", "law", "noting", "drafting", "pio", "legal"],
    "Financial Management & GFR": ["gfr", "pfms", "budget", "audit", "finance", "accounting", "expenditure"],
    "Public Procurement & GeM": ["gem", "procurement", "tender", "bid", "vendor", "contract"],
    "Digital Literacy & e-Office": ["e-office", "eoffice", "esign", "efile", "digital", "ms office"],
    "Citizen-Centric Communication": ["cpgrams", "grievance", "citizen", "communication", "stakeholder"],
    "Ethical Governance & Integrity": ["ethics", "integrity", "governance", "transparency", "compliance"],
    "Data-Driven Policy Analysis": ["policy", "kpi", "monitoring", "evaluation", "scheme"],
    "Project & Time Management": ["project", "agile", "scrum", "milestone", "jira", "planning"],
    "Leadership & Team Synergy": ["leadership", "team", "mentoring", "coordination", "director"],
}


def extract_text_from_uploaded_resume(uploaded_file) -> str:
    """Extract plain text from an uploaded PDF or TXT resume."""
    name = (uploaded_file.name or "").lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(uploaded_file)
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    raw = uploaded_file.read()
    return raw.decode("utf-8", errors="ignore").strip()


@transaction.atomic
def extract_skills_from_resume(user, resume_text: str) -> list[dict]:
    """
    Parse resume text to auto-detect competencies and estimated proficiency (1-5).
    Uses Claude API if configured; falls back to keyword + TF-IDF cosine matching offline.
    Updates UserCompetencyLevel and logs LevelHistory.
    """
    competencies = list(Competency.objects.all())
    if not competencies or not resume_text.strip():
        return []

    comp_by_name = {c.name.lower(): c for c in competencies}
    detected: dict[int, tuple[Competency, float]] = {}

    # Try Claude API first if key is present
    prompt = (
        "Extract matching competencies from this resume/bio and rate each 1 to 5.\n"
        f"Available competencies: {', '.join(c.name for c in competencies)}\n"
        f"Resume:\n{resume_text[:3500]}\n"
        'Return ONLY JSON list: [{"competency": "exact name", "level": 3}]'
    )
    raw = _call_claude_text(prompt, max_tokens=800)
    if raw:
        try:
            parsed = json.loads(raw.strip("`").lstrip("json").strip())
            if isinstance(parsed, list):
                for item in parsed:
                    c = comp_by_name.get(str(item.get("competency", "")).lower())
                    if c:
                        lvl = max(1.0, min(5.0, float(item.get("level", 3))))
                        detected[c.id] = (c, round(lvl, 1))
        except Exception:
            detected.clear()

    # Deterministic offline keyword + TF-IDF fallback
    if not detected:
        lower_text = resume_text.lower()
        comp_texts = [f"{c.name} {c.description}" for c in competencies]
        vec = TfidfVectorizer(stop_words="english")
        mat = vec.fit_transform([resume_text] + comp_texts)
        sims = cosine_similarity(mat[0:1], mat[1:]).flatten()

        for idx, c in enumerate(competencies):
            keywords = RESUME_KEYWORD_MAP.get(c.name, [c.name.lower()])
            hits = sum(1 for kw in keywords if kw in lower_text)
            sim = float(sims[idx])
            if hits >= 2 or sim >= 0.14:
                est = min(5.0, max(2.0, round(2.0 + hits * 0.7 + sim * 2.0, 1)))
                detected[c.id] = (c, est)

    results = []
    for comp, lvl in detected.values():
        record_level(user, comp, lvl, source=LevelSource.SELF)
        results.append({"competency": comp.name, "level": lvl})
    return results


@transaction.atomic
def apply_to_job(user, job: JobPosting, cover_note: str = "") -> JobApplication:
    """Create or update a formal JobApplication with a verified skill snapshot."""
    summary = compute_job_match(user, job)
    req_comp_ids = [item.competency.id for item in summary.all_items]
    verified_cnt = UserCompetencyLevel.objects.filter(
        user=user,
        competency_id__in=req_comp_ids,
        source__in=[LevelSource.QUIZ, LevelSource.MANAGER],
    ).count()

    app, _ = JobApplication.objects.update_or_create(
        job=job,
        applicant=user,
        defaults={
            "match_percent_snapshot": summary.match_percent,
            "verified_skills_count": verified_cnt,
            "cover_note": cover_note.strip(),
        },
    )
    return app


def get_job_applicants_leaderboard(job: JobPosting) -> list[dict]:
    """Return applicants ranked by live Match % and verified skills count."""
    applications = list(
        JobApplication.objects.filter(job=job).select_related("applicant", "applicant__job_role")
    )
    leaderboard = []
    for app in applications:
        summary = compute_job_match(app.applicant, job)
        req_ids = [i.competency.id for i in summary.all_items]
        levels = {
            ul.competency_id: ul.source
            for ul in UserCompetencyLevel.objects.filter(user=app.applicant, competency_id__in=req_ids)
        }
        verified_cnt = sum(1 for s in levels.values() if s in (LevelSource.QUIZ, LevelSource.MANAGER))
        self_cnt = sum(1 for s in levels.values() if s == LevelSource.SELF)
        missing_mandatory = [
            i.competency.name for i in summary.missing_skills if i.is_mandatory
        ]
        leaderboard.append(
            {
                "application": app,
                "live_match": summary.match_percent,
                "verified_count": verified_cnt,
                "self_count": self_cnt,
                "missing_mandatory": missing_mandatory,
            }
        )
    leaderboard.sort(key=lambda x: (-x["live_match"], -x["verified_count"]))
    return leaderboard
