"""Models for iGOT Karmayogi courses, competency tags, and learner enrollments."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.competencies.models import Competency


class Course(models.Model):
    """Curated iGOT Karmayogi training course."""

    title = models.CharField(max_length=220, unique=True)
    description = models.TextField()
    provider = models.CharField(max_length=100, default="iGOT Karmayogi")
    url = models.URLField(max_length=500, default="https://igotkarmayogi.gov.in")
    duration_hours = models.FloatField(validators=[MinValueValidator(0.5)], default=2.0)
    difficulty = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        default=2,
        db_index=True,
    )
    thumbnail = models.URLField(max_length=500, blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)

    competencies = models.ManyToManyField(
        Competency,
        through="CourseCompetency",
        related_name="courses",
    )

    class Meta:
        ordering = ["difficulty", "title"]
        indexes = [
            models.Index(fields=["is_active", "difficulty"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.provider})"


class CourseCompetency(models.Model):
    """Mapping between a Course and the Competency level it covers."""

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="course_competencies")
    competency = models.ForeignKey(
        Competency, on_delete=models.CASCADE, related_name="course_competencies"
    )
    level_covered = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        default=3,
    )

    class Meta:
        unique_together = ("course", "competency")
        verbose_name_plural = "Course Competencies"

    def __str__(self) -> str:
        return f"{self.course.title} -> {self.competency.name} (Lvl {self.level_covered})"


class Enrollment(models.Model):
    """Learner enrollment and progress tracking for an iGOT course."""

    class Status(models.TextChoices):
        RECOMMENDED = "RECOMMENDED", "Recommended"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments"
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.IN_PROGRESS, db_index=True
    )
    progress_percent = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        default=0,
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "course")
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"{self.user.username} - {self.course.title} ({self.status})"
