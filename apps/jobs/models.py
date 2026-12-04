"""Models for Recruiter/Manager Job Postings, Skill Requirements, and Day-Wise AI Study Plans."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.competencies.models import Competency, Role
from apps.courses.models import Course
from apps.quizzes.models import Quiz


class JobPosting(models.Model):
    """Job opening posted by a Manager or Recruiter (Tech or Non-Tech) with closing deadline."""

    class JobType(models.TextChoices):
        TECH = "TECH", "Technical"
        NON_TECH = "NON_TECH", "Non-Technical"

    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posted_jobs",
    )
    title = models.CharField(max_length=200)
    organization = models.CharField(max_length=180, default="Government of India / Ministry")
    job_type = models.CharField(
        max_length=20,
        choices=JobType.choices,
        default=JobType.TECH,
        db_index=True,
    )
    location = models.CharField(max_length=120, default="New Delhi / Hybrid")
    experience_level = models.CharField(max_length=80, default="0-3 Years / Entry-Mid")
    linked_role = models.ForeignKey(
        Role,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_postings",
    )
    description = models.TextField()
    closing_date = models.DateField(db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["closing_date", "-created_at"]
        indexes = [
            models.Index(fields=["is_active", "job_type", "closing_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.get_job_type_display()}) — Closes {self.closing_date}"

    @property
    def days_remaining(self) -> int:
        return (self.closing_date - timezone.localdate()).days

    @property
    def is_open(self) -> bool:
        return self.is_active and self.days_remaining >= 0


class JobSkillRequirement(models.Model):
    """Competency / Skill required for a JobPosting with target proficiency (1-5)."""

    job = models.ForeignKey(JobPosting, on_delete=models.CASCADE, related_name="requirements")
    competency = models.ForeignKey(
        Competency, on_delete=models.CASCADE, related_name="job_requirements"
    )
    required_level = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        default=3,
    )
    is_mandatory = models.BooleanField(default=True)

    class Meta:
        unique_together = ("job", "competency")
        ordering = ["-is_mandatory", "-required_level", "competency__name"]

    def __str__(self) -> str:
        return f"{self.job.title} -> {self.competency.name} (Lvl {self.required_level})"


class StudyPlan(models.Model):
    """User's day-by-day preparation roadmap tailored to closing a JobPosting's skill gaps."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="study_plans"
    )
    job = models.ForeignKey(
        JobPosting, null=True, blank=True, on_delete=models.SET_NULL, related_name="study_plans"
    )
    title = models.CharField(max_length=220)
    total_days = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(90)],
        default=7,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"{self.user.username} — {self.title} ({self.total_days} days)"

    @property
    def completed_days_count(self) -> int:
        return self.days.filter(is_completed=True).count()

    @property
    def progress_percent(self) -> int:
        total = self.days.count()
        if total == 0:
            return 0
        return int(round((self.completed_days_count / total) * 100))


class StudyPlanDay(models.Model):
    """A single day's topic, AI study notes, linked iGOT course, and verification quiz."""

    plan = models.ForeignKey(StudyPlan, on_delete=models.CASCADE, related_name="days")
    day_number = models.PositiveSmallIntegerField()
    competency = models.ForeignKey(
        Competency, on_delete=models.CASCADE, related_name="study_plan_days"
    )
    topic_title = models.CharField(max_length=240)
    focus_summary = models.TextField(blank=True, default="")
    gap_to_close = models.FloatField(default=0.0)
    recommended_course = models.ForeignKey(
        Course, null=True, blank=True, on_delete=models.SET_NULL, related_name="study_days"
    )
    ai_notes = models.TextField(blank=True, default="")
    notes_generated = models.BooleanField(default=False)
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    linked_quiz = models.ForeignKey(
        Quiz, null=True, blank=True, on_delete=models.SET_NULL, related_name="study_days"
    )

    class Meta:
        unique_together = ("plan", "day_number")
        ordering = ["day_number"]

    def __str__(self) -> str:
        return f"Day {self.day_number}: {self.topic_title}"


class JobApplication(models.Model):
    """Formal application by an Employee/Job Seeker with verified skill match snapshot."""

    class Status(models.TextChoices):
        APPLIED = "APPLIED", "Applied"
        SHORTLISTED = "SHORTLISTED", "Shortlisted"
        REJECTED = "REJECTED", "Not Selected"

    job = models.ForeignKey(JobPosting, on_delete=models.CASCADE, related_name="applications")
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="job_applications"
    )
    match_percent_snapshot = models.FloatField(default=0.0)
    verified_skills_count = models.PositiveSmallIntegerField(default=0)
    cover_note = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.APPLIED, db_index=True
    )
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("job", "applicant")
        ordering = ["-match_percent_snapshot", "-verified_skills_count", "-applied_at"]

    def __str__(self) -> str:
        return f"{self.applicant.username} -> {self.job.title} ({self.match_percent_snapshot}%)"
