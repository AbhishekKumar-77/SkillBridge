"""Models for persistent in-app notifications."""
from django.conf import settings
from django.db import models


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
