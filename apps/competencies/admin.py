from django.contrib import admin
from .models import Competency, Role, RoleCompetency


class RoleCompetencyInline(admin.TabularInline):
    model = RoleCompetency
    extra = 1
    autocomplete_fields = ["competency"]


@admin.register(Competency)
class CompetencyAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "icon")
    list_filter = ("category",)
    search_fields = ("name", "description")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)
    inlines = [RoleCompetencyInline]


@admin.register(RoleCompetency)
class RoleCompetencyAdmin(admin.ModelAdmin):
    list_display = ("role", "competency", "required_level")
    list_filter = ("role", "competency__category")
    search_fields = ("role__name", "competency__name")
