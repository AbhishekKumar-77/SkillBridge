from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "role_type", "job_role", "department", "designation", "is_staff")
    list_filter = ("role_type", "job_role", "department", "is_staff", "is_active")
    search_fields = ("username", "email", "first_name", "last_name", "department", "designation")
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "Government Role & Profile",
            {"fields": ("role_type", "job_role", "department", "designation", "avatar")},
        ),
    )
