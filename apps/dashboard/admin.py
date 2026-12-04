from django.contrib import admin
from .models import NewsItem, Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "title", "category", "is_read", "created_at")
    list_filter = ("category", "is_read")
    search_fields = ("user__username", "title", "message")


@admin.register(NewsItem)
class NewsItemAdmin(admin.ModelAdmin):
    list_display = ("title", "source_name", "category", "published_date", "is_live", "is_published")
    list_filter = ("category", "is_live", "is_published", "published_date")
    search_fields = ("title", "source_name", "summary", "highlights")
