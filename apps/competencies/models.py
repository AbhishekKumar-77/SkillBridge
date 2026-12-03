"""Models for Competencies, Government Job Roles, and Role-Competency requirements."""
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Competency(models.Model):
    """A Mission Karmayogi competency (Behavioral, Functional, or Domain)."""

    class Category(models.TextChoices):
        BEHAVIORAL = "BEHAVIORAL", "Behavioral"
        FUNCTIONAL = "FUNCTIONAL", "Functional"
        DOMAIN = "DOMAIN", "Domain"

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField()
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.FUNCTIONAL,
        db_index=True,
    )
    icon = models.CharField(max_length=60, default="bi-award")

    class Meta:
        ordering = ["category", "name"]
        verbose_name_plural = "Competencies"

    def __str__(self) -> str:
        return f"{self.name} ({self.get_category_display()})"


class Role(models.Model):
    """A government job role with required competency levels."""

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class RoleCompetency(models.Model):
    """Required proficiency level (1-5) of a competency for a specific role."""

    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="role_competencies")
    competency = models.ForeignKey(
        Competency, on_delete=models.CASCADE, related_name="role_competencies"
    )
    required_level = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        default=3,
    )

    class Meta:
        unique_together = ("role", "competency")
        ordering = ["role", "-required_level", "competency__name"]
        verbose_name_plural = "Role Competencies"

    def __str__(self) -> str:
        return f"{self.role.name} -> {self.competency.name} (Req: {self.required_level})"
