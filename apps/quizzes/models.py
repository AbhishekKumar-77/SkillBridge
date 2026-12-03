"""Models for Quizzes, Questions, Options, Attempts, and Answer tracking."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.competencies.models import Competency
from apps.courses.models import Course


class Quiz(models.Model):
    """A competency assessment quiz (manual or AI-generated)."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft (Pending Approval)"
        APPROVED = "APPROVED", "Approved (Live)"

    competency = models.ForeignKey(
        Competency, on_delete=models.CASCADE, related_name="quizzes"
    )
    course = models.ForeignKey(
        Course, null=True, blank=True, on_delete=models.SET_NULL, related_name="quizzes"
    )
    title = models.CharField(max_length=220)
    difficulty = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        default=2,
        db_index=True,
    )
    created_by_ai = models.BooleanField(default=False)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Quizzes"

    def __str__(self) -> str:
        return f"{self.title} ({self.get_status_display()})"


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text = models.TextField()
    explanation = models.TextField(blank=True, default="")
    difficulty = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        default=2,
    )

    def __str__(self) -> str:
        return self.text[:80]


class Option(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="options")
    text = models.CharField(max_length=400)
    is_correct = models.BooleanField(default=False)

    def __str__(self) -> str:
        return f"{self.text[:60]} ({'Correct' if self.is_correct else 'Wrong'})"


class QuizAttempt(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="quiz_attempts"
    )
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    score_percent = models.FloatField(default=0.0)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    # Feedback loop audit fields
    previous_level = models.FloatField(null=True, blank=True)
    new_level = models.FloatField(null=True, blank=True)
    previous_gap = models.FloatField(null=True, blank=True)
    new_gap = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"{self.user.username} - {self.quiz.title} ({self.score_percent:.1f}%)"


class AttemptAnswer(models.Model):
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_option = models.ForeignKey(
        Option, null=True, blank=True, on_delete=models.SET_NULL
    )
    is_correct = models.BooleanField(default=False)

    class Meta:
        unique_together = ("attempt", "question")
