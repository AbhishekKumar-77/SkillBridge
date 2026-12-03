"""Models for tracking user competency levels and historical progress."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.competencies.models import Competency


class LevelSource(models.TextChoices):
    SELF = "SELF", "Self Assessment"
    QUIZ = "QUIZ", "AI Quiz"
    MANAGER = "MANAGER", "Manager Review"


class UserCompetencyLevel(models.Model):
    """Current proficiency level (0-5) of a user for a given competency."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="competency_levels"
    )
    competency = models.ForeignKey(
        Competency, on_delete=models.CASCADE, related_name="user_levels"
    )
    current_level = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(5.0)],
        default=1.0,
    )
    source = models.CharField(
        max_length=20, choices=LevelSource.choices, default=LevelSource.SELF
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "competency")
        ordering = ["competency__name"]
        indexes = [
            models.Index(fields=["user", "competency"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.username} | {self.competency.name}: {self.current_level:.2f}"


class LevelHistory(models.Model):
    """Append-only history of competency level changes for progress charting."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="level_history"
    )
    competency = models.ForeignKey(
        Competency, on_delete=models.CASCADE, related_name="level_history"
    )
    level = models.FloatField(validators=[MinValueValidator(0.0), MaxValueValidator(5.0)])
    source = models.CharField(
        max_length=20, choices=LevelSource.choices, default=LevelSource.SELF
    )
    recorded_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["recorded_at"]
        indexes = [
            models.Index(fields=["user", "recorded_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.user.username} | {self.competency.name}: {self.level:.2f} ({self.source})"
