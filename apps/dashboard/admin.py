from django.contrib import admin
from .models import NewsItem, Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "title", "category", "is_read", "created_at")
    list_filter = ("category", "is_read")
    search_fields = ("user__username", "title", "message")


@admin.register(NewsItem)
class NewsItemAdmin(admin.ModelAdmin):
    list_display = ("title", "edition_label", "category", "accent_theme", "published_date", "is_published")
    list_filter = ("category", "accent_theme", "is_published", "published_date")
    search_fields = ("title", "summary", "highlights")
