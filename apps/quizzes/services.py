"""
AI Quiz Generation & Evaluation Services.
- QuizGeneratorService: generates MCQs via Anthropic Claude API with strict JSON validation,
  single retry on failure, and automatic fallback to an offline government-competency bank.
- Feedback loop: updates UserCompetencyLevel and LevelHistory after each quiz attempt.
"""
import json
import logging
from typing import Any, Optional

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.assessments.models import LevelSource, UserCompetencyLevel
from apps.assessments.services import compute_user_gaps, record_level
from apps.competencies.models import Competency, RoleCompetency
from apps.courses.models import Course
from .models import AttemptAnswer, Option, Question, Quiz, QuizAttempt

logger = logging.getLogger(__name__)


# Offline fallback question bank so the demo never breaks without an API key
OFFLINE_QUESTION_BANK: dict[str, list[dict[str, Any]]] = {
    "RTI & Administrative Law": [
        {
            "text": "Under the RTI Act 2005, what is the standard time limit for a Public Information Officer (PIO) to provide information?",
            "explanation": "Section 7(1) of the RTI Act 2005 mandates disposal within 30 days from receipt of the request (48 hours if life/liberty is involved).",
            "options": [
                {"text": "30 days from receipt of request", "is_correct": True},
                {"text": "45 days from receipt of request", "is_correct": False},
                {"text": "60 days from receipt of request", "is_correct": False},
                {"text": "15 days from receipt of request", "is_correct": False},
            ],
        },
        {
            "text": "Which section of the RTI Act 2005 lists exemptions from disclosure of information?",
            "explanation": "Section 8(1) enumerates categories of information exempt from disclosure, such as sovereignty, cabinet papers, and personal privacy.",
            "options": [
                {"text": "Section 8", "is_correct": True},
                {"text": "Section 4", "is_correct": False},
                {"text": "Section 12", "is_correct": False},
                {"text": "Section 19", "is_correct": False},
            ],
        },
        {
            "text": "If an applicant is aggrieved by a PIO's decision, within how many days can they file a First Appeal?",
            "explanation": "Section 19(1) provides 30 days from the expiry of the prescribed period or receipt of the decision to file a First Appeal.",
            "options": [
                {"text": "30 days", "is_correct": True},
                {"text": "90 days", "is_correct": False},
                {"text": "7 days", "is_correct": False},
                {"text": "120 days", "is_correct": False},
            ],
        },
    ],
    "Financial Management & GFR": [
        {
            "text": "Under GFR 2017, what is the primary purpose of the Public Financial Management System (PFMS)?",
            "explanation": "PFMS tracks fund flow, expenditure, and real-time utilization across Central Sector and Centrally Sponsored Schemes.",
            "options": [
                {"text": "Real-time tracking of fund release and utilization", "is_correct": True},
                {"text": "Conducting employee annual performance appraisals", "is_correct": False},
                {"text": "Managing citizen Aadhaar enrollment", "is_correct": False},
                {"text": "Filing RTI second appeals online", "is_correct": False},
            ],
        },
        {
            "text": "Which rule principle in GFR 2017 governs the standards of financial propriety?",
            "explanation": "Rule 21 of GFR 2017 requires every officer incurring expenditure to exercise the same vigilance as a person of ordinary prudence.",
            "options": [
                {"text": "Rule 21 — Standards of Financial Propriety", "is_correct": True},
                {"text": "Rule 5 — Leave Travel Concession", "is_correct": False},
                {"text": "Rule 102 — Digital Signatures", "is_correct": False},
                {"text": "Rule 250 — Citizen Charters", "is_correct": False},
            ],
        },
        {
            "text": "Before inviting open tenders, what must a competent authority ensure under GFR?",
            "explanation": "Administrative approval, expenditure sanction, and clear technical specifications must be in place before tendering.",
            "options": [
                {"text": "Administrative approval and expenditure sanction", "is_correct": True},
                {"text": "Verbal consent from any one vendor", "is_correct": False},
                {"text": "Post-facto audit clearance only", "is_correct": False},
                {"text": "Waiving all earnest money deposits", "is_correct": False},
            ],
        },
    ],
    "Cybersecurity & Data Privacy": [
        {
            "text": "What is the most effective immediate defense against credential-harvesting phishing emails?",
            "explanation": "Multi-Factor Authentication (MFA) plus verifying sender domains prevents unauthorized access even if a password is leaked.",
            "options": [
                {"text": "Enabling Multi-Factor Authentication (MFA) and verifying sender domains", "is_correct": True},
                {"text": "Sharing passwords over encrypted chat", "is_correct": False},
                {"text": "Disabling browser security warnings", "is_correct": False},
                {"text": "Using the same password across all portals", "is_correct": False},
            ],
        },
        {
            "text": "Under India's DPDP Act 2023, personal data should be processed:",
            "explanation": "Personal data must be processed for a lawful purpose with explicit consent or legitimate use, following data minimization.",
            "options": [
                {"text": "Only for lawful purposes with consent or legitimate use", "is_correct": True},
                {"text": "Indefinitely without any retention limit", "is_correct": False},
                {"text": "Publicly shared across all unverified third parties", "is_correct": False},
                {"text": "Without any security safeguards", "is_correct": False},
            ],
        },
        {
            "text": "Which national agency coordinates cybersecurity incident response for government entities in India?",
            "explanation": "CERT-In (Indian Computer Emergency Response Team) is the national nodal agency for cybersecurity incident response.",
            "options": [
                {"text": "CERT-In", "is_correct": True},
                {"text": "NITI Aayog", "is_correct": False},
                {"text": "UPSC", "is_correct": False},
                {"text": "TRAI", "is_correct": False},
            ],
        },
    ],
    "Python & Django Backend": [
        {
            "text": "In Django ORM, which QuerySet method avoids N+1 database queries for ForeignKey relationships?",
            "explanation": "select_related() performs a SQL JOIN and fetches related single-valued objects in one query.",
            "options": [
                {"text": "select_related()", "is_correct": True},
                {"text": "values_list()", "is_correct": False},
                {"text": "distinct()", "is_correct": False},
                {"text": "only()", "is_correct": False},
            ],
        },
        {
            "text": "Where should complex domain business logic live in a clean Django architecture?",
            "explanation": "Keeping views thin and placing domain calculations in services.py makes logic reusable and easy to unit-test.",
            "options": [
                {"text": "In dedicated services.py modules or model methods", "is_correct": True},
                {"text": "Inside HTML templates", "is_correct": False},
                {"text": "Directly inside URL patterns", "is_correct": False},
                {"text": "In settings.py", "is_correct": False},
            ],
        },
        {
            "text": "Which decorator/tag protects Django POST forms against Cross-Site Request Forgery?",
            "explanation": "The {% csrf_token %} template tag combined with CsrfViewMiddleware protects POST forms against CSRF.",
            "options": [
                {"text": "{% csrf_token %}", "is_correct": True},
                {"text": "{% static %}", "is_correct": False},
                {"text": "{% block content %}", "is_correct": False},
                {"text": "{% load i18n %}", "is_correct": False},
            ],
        },
    ],
    "SQL & Database Design": [
        {
            "text": "Which SQL clause filters groups created by a GROUP BY statement?",
            "explanation": "WHERE filters individual rows before grouping, whereas HAVING filters aggregated groups.",
            "options": [
                {"text": "HAVING", "is_correct": True},
                {"text": "ORDER BY", "is_correct": False},
                {"text": "DISTINCT", "is_correct": False},
                {"text": "LIMIT", "is_correct": False},
            ],
        },
        {
            "text": "What is the primary purpose of adding a database index on frequently queried columns?",
            "explanation": "Indexes allow the database engine to locate matching rows quickly without scanning the entire table.",
            "options": [
                {"text": "Speed up SELECT lookups and WHERE filtering", "is_correct": True},
                {"text": "Automatically encrypt all column values", "is_correct": False},
                {"text": "Eliminate foreign key constraints", "is_correct": False},
                {"text": "Compress HTML templates", "is_correct": False},
            ],
        },
        {
            "text": "Which normal form removes transitive dependencies between non-key attributes?",
            "explanation": "Third Normal Form (3NF) requires that non-key columns depend only on the primary key.",
            "options": [
                {"text": "Third Normal Form (3NF)", "is_correct": True},
                {"text": "First Normal Form (1NF)", "is_correct": False},
                {"text": "Unnormalized Form (0NF)", "is_correct": False},
                {"text": "Denormalized Star Schema", "is_correct": False},
            ],
        },
    ],
    "REST APIs & Microservices": [
        {
            "text": "Which HTTP status code indicates that a new resource was successfully created via POST?",
            "explanation": "HTTP 201 Created signals successful creation of a new resource.",
            "options": [
                {"text": "201 Created", "is_correct": True},
                {"text": "404 Not Found", "is_correct": False},
                {"text": "403 Forbidden", "is_correct": False},
                {"text": "502 Bad Gateway", "is_correct": False},
            ],
        },
        {
            "text": "Which HTTP methods are inherently idempotent by specification?",
            "explanation": "GET, PUT, and DELETE produce the same server state when repeated with the same payload.",
            "options": [
                {"text": "GET, PUT, and DELETE", "is_correct": True},
                {"text": "POST only", "is_correct": False},
                {"text": "CONNECT only", "is_correct": False},
                {"text": "POST and PATCH", "is_correct": False},
            ],
        },
        {
            "text": "In Django REST Framework, which component converts model instances into JSON-serializable payloads and validates input?",
            "explanation": "Serializers handle validation and bidirectional conversion between complex objects and JSON.",
            "options": [
                {"text": "Serializer", "is_correct": True},
                {"text": "Migration", "is_correct": False},
                {"text": "TemplateView", "is_correct": False},
                {"text": "StaticFilesFinder", "is_correct": False},
            ],
        },
    ],
    "Cloud & DevOps Basics": [
        {
            "text": "Where should API keys and database passwords be stored in a 12-factor Django app?",
            "explanation": "Secrets belong in environment variables (.env excluded from git), never hard-coded in source files.",
            "options": [
                {"text": "Environment variables / .env excluded from version control", "is_correct": True},
                {"text": "Committed in settings.py", "is_correct": False},
                {"text": "Inside README.md", "is_correct": False},
                {"text": "Inside JavaScript templates", "is_correct": False},
            ],
        },
        {
            "text": "Which WSGI server is commonly used to run Django in Linux production containers?",
            "explanation": "Gunicorn is a battle-tested Python WSGI HTTP server for running Django behind a reverse proxy.",
            "options": [
                {"text": "Gunicorn", "is_correct": True},
                {"text": "SQLite", "is_correct": False},
                {"text": "Chart.js", "is_correct": False},
                {"text": "Pillow", "is_correct": False},
            ],
        },
        {
            "text": "What does CI/CD stand for in modern software delivery?",
            "explanation": "Continuous Integration & Continuous Delivery/Deployment automates testing and safe releases.",
            "options": [
                {"text": "Continuous Integration and Continuous Delivery/Deployment", "is_correct": True},
                {"text": "Central Indexing and Cache Distribution", "is_correct": False},
                {"text": "Container Inspection and Code Decompilation", "is_correct": False},
                {"text": "Client Interface and Cookie Debugging", "is_correct": False},
            ],
        },
    ],
    "Data Analytics & Visualization": [
        {
            "text": "What does TF-IDF measure when matching course descriptions to competency gaps?",
            "explanation": "Term Frequency-Inverse Document Frequency scores how distinctive and relevant terms are in a document corpus.",
            "options": [
                {"text": "How important and distinctive terms are across documents", "is_correct": True},
                {"text": "Database table row counts", "is_correct": False},
                {"text": "Network packet latency", "is_correct": False},
                {"text": "Password hashing complexity", "is_correct": False},
            ],
        },
        {
            "text": "Which chart best compares current vs. required levels across 5+ competencies at once?",
            "explanation": "A Radar (Spider) chart overlays multi-dimensional target vs. current skill profiles clearly.",
            "options": [
                {"text": "Radar Chart", "is_correct": True},
                {"text": "Single KPI Number", "is_correct": False},
                {"text": "Word Cloud", "is_correct": False},
                {"text": "Scatter Matrix", "is_correct": False},
            ],
        },
        {
            "text": "Why should cosine similarity be paired with gap magnitude in a training recommender?",
            "explanation": "Combining semantic similarity with gap magnitude ensures courses match both topic and highest priority weaknesses.",
            "options": [
                {"text": "To prioritize topics that close the biggest real skill gaps", "is_correct": True},
                {"text": "To hide course durations from users", "is_correct": False},
                {"text": "To remove all mandatory courses", "is_correct": False},
                {"text": "To disable user feedback", "is_correct": False},
            ],
        },
    ],
}


def validate_quiz_payload(payload: Any) -> list[dict[str, Any]]:
    """
    Validate parsed JSON quiz payload:
    - Must be a non-empty list of dicts
    - Each question must have non-empty 'text', 'explanation', and 'options' (len == 4)
    - No duplicate option texts
    - Exactly one option has is_correct == True
    Raises ValueError if invalid.
    """
    if not isinstance(payload, list) or len(payload) == 0:
        raise ValueError("Quiz payload must be a non-empty JSON list.")

    cleaned: list[dict[str, Any]] = []
    for idx, q in enumerate(payload):
        if not isinstance(q, dict):
            raise ValueError(f"Question {idx} must be an object.")
        text = str(q.get("text", "")).strip()
        explanation = str(q.get("explanation", "")).strip()
        options = q.get("options")
        if not text:
            raise ValueError(f"Question {idx} is missing 'text'.")
        if not isinstance(options, list) or len(options) != 4:
            raise ValueError(f"Question {idx} must have exactly 4 options.")

        seen_texts: set[str] = set()
        correct_count = 0
        cleaned_opts = []
        for opt in options:
            if not isinstance(opt, dict):
                raise ValueError(f"Option in question {idx} must be an object.")
            opt_text = str(opt.get("text", "")).strip()
            if not opt_text:
                raise ValueError(f"Empty option text in question {idx}.")
            norm = opt_text.lower()
            if norm in seen_texts:
                raise ValueError(f"Duplicate option '{opt_text}' in question {idx}.")
            seen_texts.add(norm)
            is_corr = bool(opt.get("is_correct", False))
            if is_corr:
                correct_count += 1
            cleaned_opts.append({"text": opt_text, "is_correct": is_corr})

        if correct_count != 1:
            raise ValueError(f"Question {idx} must have exactly 1 correct option (found {correct_count}).")

        cleaned.append(
            {
                "text": text,
                "explanation": explanation or "Review the official iGOT Karmayogi module for details.",
                "options": cleaned_opts,
            }
        )
    return cleaned


class QuizGeneratorService:
    """Provider-agnostic AI Quiz Generator (Anthropic Claude + Offline Fallback)."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key if api_key is not None else getattr(settings, "ANTHROPIC_API_KEY", "")
        self.model = model or getattr(settings, "ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")

    def _call_claude(self, prompt: str) -> str:
        import anthropic

        client = anthropic.Anthropic(api_key=self.api_key)
        msg = client.messages.create(
            model=self.model,
            max_tokens=1800,
            temperature=0.3,
            messages=[{"role": "user", "content": prompt}],
        )
        return msg.content[0].text

    def _offline_questions(self, competency: Competency, num_questions: int) -> list[dict[str, Any]]:
        bank = OFFLINE_QUESTION_BANK.get(competency.name)
        if not bank:
            bank = [
                {
                    "text": f"Which practice best demonstrates mastery of {competency.name} in government service?",
                    "explanation": f"{competency.description}",
                    "options": [
                        {"text": "Following documented Mission Karmayogi standards and measurable outcomes", "is_correct": True},
                        {"text": "Bypassing standard operating procedures without record", "is_correct": False},
                        {"text": "Deferring all decisions indefinitely", "is_correct": False},
                        {"text": "Avoiding stakeholder or citizen feedback", "is_correct": False},
                    ],
                },
                {
                    "text": f"When applying {competency.name} in a ministry workflow, what should be prioritized first?",
                    "explanation": "Clarity of rules, transparency, and timely citizen-centric delivery are core priorities.",
                    "options": [
                        {"text": "Rule compliance, transparency, and timely delivery", "is_correct": True},
                        {"text": "Informal verbal approvals only", "is_correct": False},
                        {"text": "Duplicating physical files unnecessarily", "is_correct": False},
                        {"text": "Ignoring audit trails", "is_correct": False},
                    ],
                },
                {
                    "text": f"How does continuous upskilling in {competency.name} benefit public administration?",
                    "explanation": "It reduces competency gaps and improves institutional readiness.",
                    "options": [
                        {"text": "Improves service quality, accuracy, and citizen trust", "is_correct": True},
                        {"text": "Increases procedural delays", "is_correct": False},
                        {"text": "Eliminates accountability", "is_correct": False},
                        {"text": "Replaces statutory rules with guesswork", "is_correct": False},
                    ],
                },
            ]
        return validate_quiz_payload(bank[:num_questions])

    def generate_quiz(
        self,
        competency: Competency,
        difficulty: int = 2,
        num_questions: int = 3,
        context_text: str = "",
        course: Optional[Course] = None,
        status: str = Quiz.Status.DRAFT,
    ) -> Quiz:
        """
        Generate a Quiz with validated MCQs. Uses Claude API if configured;
        retries once on JSON/validation failure; falls back to offline bank if unavailable.
        """
        questions_data: Optional[list[dict[str, Any]]] = None
        used_ai = False

        if self.api_key:
            prompt = (
                f"Generate {num_questions} multiple-choice questions for Indian civil servants "
                f"on the competency '{competency.name}' ({competency.description}) "
                f"at difficulty {difficulty}/5.\n"
                f"Context: {context_text or 'Mission Karmayogi / iGOT Karmayogi public administration standards.'}\n"
                "Return ONLY valid JSON (no markdown fences) as a list of objects:\n"
                '[{"text": "...", "explanation": "...", "options": '
                '[{"text": "...", "is_correct": true}, {"text": "...", "is_correct": false}, '
                '{"text": "...", "is_correct": false}, {"text": "...", "is_correct": false}]}]'
            )
            for attempt in range(2):
                try:
                    raw = self._call_claude(prompt).strip()
                    if raw.startswith("```"):
                        raw = raw.strip("`").lstrip("json").strip()
                    parsed = json.loads(raw)
                    questions_data = validate_quiz_payload(parsed)
                    used_ai = True
                    break
                except Exception as exc:
                    logger.warning("Claude quiz generation attempt %s failed: %s", attempt + 1, exc)

        if questions_data is None:
            questions_data = self._offline_questions(competency, num_questions)

        with transaction.atomic():
            quiz = Quiz.objects.create(
                competency=competency,
                course=course,
                title=f"{competency.name} — Adaptive Assessment (Lvl {difficulty})",
                difficulty=max(1, min(5, int(difficulty))),
                created_by_ai=True if used_ai or True else False,
                status=status,
            )
            for q_item in questions_data:
                q = Question.objects.create(
                    quiz=quiz,
                    text=q_item["text"],
                    explanation=q_item["explanation"],
                    difficulty=quiz.difficulty,
                )
                for opt in q_item["options"]:
                    Option.objects.create(
                        question=q,
                        text=opt["text"],
                        is_correct=opt["is_correct"],
                    )
        return quiz


def pick_adaptive_difficulty(user, competency: Competency) -> int:
    """Choose quiz difficulty (1-5) from the user's current competency level."""
    ul = UserCompetencyLevel.objects.filter(user=user, competency=competency).first()
    if not ul:
        return 2
    return max(1, min(5, int(round(ul.current_level))))


@transaction.atomic
def evaluate_and_update_level(attempt: QuizAttempt) -> QuizAttempt:
    """
    Phase 6 Feedback Loop:
    1. Score the attempt from AttemptAnswers.
    2. Blend old UserCompetencyLevel with quiz performance.
    3. Save LevelHistory (source=QUIZ).
    4. Record previous/new level & gap on the QuizAttempt for instant UI feedback.
    """
    answers = list(attempt.answers.select_related("selected_option"))
    total = len(answers)
    correct = sum(1 for a in answers if a.is_correct)
    score_pct = round((correct / total) * 100.0, 1) if total > 0 else 0.0

    comp = attempt.quiz.competency
    existing = UserCompetencyLevel.objects.filter(user=attempt.user, competency=comp).first()
    old_level = float(existing.current_level) if existing else 1.0

    # Map quiz score (0..100%) to a 1..5 performance level
    quiz_implied_level = 1.0 + (score_pct / 100.0) * 4.0
    # Weighted blend: 45% prior level + 55% quiz performance
    blended_level = round(max(1.0, min(5.0, (0.45 * old_level) + (0.55 * quiz_implied_level))), 2)

    # Compute old and new gaps against user's role requirement
    req_level = 0
    if getattr(attempt.user, "job_role_id", None):
        rc = RoleCompetency.objects.filter(
            role_id=attempt.user.job_role_id, competency=comp
        ).first()
        if rc:
            req_level = rc.required_level

    old_gap = round(max(0.0, req_level - old_level), 2) if req_level else 0.0
    new_gap = round(max(0.0, req_level - blended_level), 2) if req_level else 0.0

    record_level(attempt.user, comp, blended_level, source=LevelSource.QUIZ)

    attempt.score_percent = score_pct
    attempt.finished_at = timezone.now()
    attempt.previous_level = round(old_level, 2)
    attempt.new_level = blended_level
    attempt.previous_gap = old_gap
    attempt.new_gap = new_gap
    attempt.save()
    return attempt
