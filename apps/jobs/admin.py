from django.contrib import admin
from .models import JobApplication, JobPosting, JobSkillRequirement, StudyPlan, StudyPlanDay


class JobSkillRequirementInline(admin.TabularInline):
    model = JobSkillRequirement
    extra = 2
    autocomplete_fields = ["competency"]


@admin.register(JobPosting)
class JobPostingAdmin(admin.ModelAdmin):
    list_display = ("title", "organization", "job_type", "closing_date", "days_remaining", "posted_by", "is_active")
    list_filter = ("job_type", "is_active", "closing_date")
    search_fields = ("title", "organization", "description")
    inlines = [JobSkillRequirementInline]


class StudyPlanDayInline(admin.TabularInline):
    model = StudyPlanDay
    extra = 0


@admin.register(StudyPlan)
class StudyPlanAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "job", "total_days", "created_at")
    search_fields = ("title", "user__username")
    inlines = [StudyPlanDayInline]


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ("job", "applicant", "match_percent_snapshot", "verified_skills_count", "status", "applied_at")
    list_filter = ("status", "job__job_type")
    search_fields = ("job__title", "applicant__username")
