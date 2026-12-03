from django.contrib import admin
from .models import Course, CourseCompetency, Enrollment


class CourseCompetencyInline(admin.TabularInline):
    model = CourseCompetency
    extra = 1
    autocomplete_fields = ["competency"]


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "provider", "duration_hours", "difficulty", "is_active")
    list_filter = ("provider", "difficulty", "is_active")
    search_fields = ("title", "description")
    inlines = [CourseCompetencyInline]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("user", "course", "status", "progress_percent", "updated_at")
    list_filter = ("status",)
    search_fields = ("user__username", "course__title")
