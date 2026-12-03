from django.contrib import admin
from .models import LevelHistory, UserCompetencyLevel


@admin.register(UserCompetencyLevel)
class UserCompetencyLevelAdmin(admin.ModelAdmin):
    list_display = ("user", "competency", "current_level", "source", "updated_at")
    list_filter = ("source", "competency__category")
    search_fields = ("user__username", "competency__name")


@admin.register(LevelHistory)
class LevelHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "competency", "level", "source", "recorded_at")
    list_filter = ("source", "recorded_at")
    search_fields = ("user__username", "competency__name")
