"""Context processor exposing unread notifications to the navbar on all pages."""
from .models import Notification


def notifications_context(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {"unread_notifications_count": 0, "navbar_notifications": []}

    qs = Notification.objects.filter(user=request.user)
    unread_count = qs.filter(is_read=False).count()
    latest = list(qs[:5])
    return {
        "unread_notifications_count": unread_count,
        "navbar_notifications": latest,
    }
