"""Custom User model for SkillBridge."""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Extended user supporting Government Employee roles, department, and designation."""

    class RoleType(models.TextChoices):
        LEARNER = "LEARNER", "Employee / Job Seeker"
        MANAGER = "MANAGER", "Manager / Recruiter"
        ADMIN = "ADMIN", "Admin"

    role_type = models.CharField(
        max_length=20,
        choices=RoleType.choices,
        default=RoleType.LEARNER,
        db_index=True,
    )
    job_role = models.ForeignKey(
        "competencies.Role",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="users",
    )
    department = models.CharField(max_length=120, blank=True, default="", db_index=True)
    designation = models.CharField(max_length=120, blank=True, default="")
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)

    class Meta:
        ordering = ["username"]
        indexes = [
            models.Index(fields=["role_type", "department"]),
        ]

    def __str__(self) -> str:
        full_name = self.get_full_name().strip()
        label = full_name if full_name else self.username
        return f"{label} ({self.get_role_type_display()})"

    @property
    def is_learner(self) -> bool:
        return self.role_type == self.RoleType.LEARNER

    @property
    def is_manager(self) -> bool:
        return self.role_type in (self.RoleType.MANAGER, self.RoleType.ADMIN) or self.is_superuser

    @property
    def is_admin_role(self) -> bool:
        return self.role_type == self.RoleType.ADMIN or self.is_superuser
