from django.contrib import admin
from .models import AttemptAnswer, Option, Question, Quiz, QuizAttempt


class OptionInline(admin.TabularInline):
    model = Option
    extra = 4


class QuestionInline(admin.StackedInline):
    model = Question
    extra = 1


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "competency", "difficulty", "created_by_ai", "status", "created_at")
    list_filter = ("status", "created_by_ai", "difficulty", "competency")
    search_fields = ("title", "competency__name")
    inlines = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("text", "quiz", "difficulty")
    inlines = [OptionInline]


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ("user", "quiz", "score_percent", "previous_gap", "new_gap", "finished_at")
    list_filter = ("quiz__competency",)
    search_fields = ("user__username", "quiz__title")
