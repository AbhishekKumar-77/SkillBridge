"""Models for persistent in-app notifications and Karmayogi Daily Newsroom."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    """Persistent notification for course assignments, job updates, and quiz approvals."""

    class Category(models.TextChoices):
        JOB = "JOB", "Job Application"
        COURSE = "COURSE", "iGOT Course Assignment"
        QUIZ = "QUIZ", "AI Quiz"
        SKILL = "SKILL", "Skill Verification"
        SYSTEM = "SYSTEM", "System"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True, default="")
    category = models.CharField(
        max_length=20, choices=Category.choices, default=Category.SYSTEM, db_index=True
    )
    link_url = models.CharField(max_length=300, blank=True, default="")
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.username}: {self.title}"


class NewsItem(models.Model):
    """Karmayogi-style daily newsroom brief / KARMApatra magazine edition."""

    class Category(models.TextChoices):
        GOVERNANCE = "GOVERNANCE", "Mission Karmayogi"
        TECH = "TECH", "AI & Digital India"
        POLICY = "POLICY", "Policy & Circulars"
        COURSES = "COURSES", "New iGOT Courses"

    class AccentTheme(models.TextChoices):
        COBALT = "COBALT", "Royal Cobalt"
        SAFFRON = "SAFFRON", "Saffron Gold"
        TEAL = "TEAL", "Emerald Teal"
        INDIGO = "INDIGO", "Deep Indigo"

    title = models.CharField(max_length=200)
    edition_label = models.CharField(max_length=80, default="DAILY BRIEF • VOL. 4")
    category = models.CharField(
        max_length=20, choices=Category.choices, default=Category.GOVERNANCE, db_index=True
    )
    accent_theme = models.CharField(
        max_length=20, choices=AccentTheme.choices, default=AccentTheme.COBALT
    )
    summary = models.CharField(max_length=320)
    highlights = models.TextField(
        help_text="One 'What's Inside' bullet per line (3-4 short highlights)."
    )
    full_article = models.TextField()
    source_name = models.CharField(max_length=120, default="iGOT / News Desk")
    source_url = models.URLField(max_length=500, default="https://igotkarmayogi.gov.in/")
    published_date = models.DateField(default=timezone.localdate, db_index=True)
    is_live = models.BooleanField(default=False, db_index=True)
    is_published = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="published_news",
    )

    class Meta:
        ordering = ["-published_date", "-id"]

    def __str__(self) -> str:
        return f"{self.title} ({self.published_date})"

    @property
    def highlight_list(self) -> list[str]:
        return [line.strip() for line in self.highlights.splitlines() if line.strip()][:4]
