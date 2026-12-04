from django.urls import path
from .views import (
    LearnerDashboardView,
    ManagerActionView,
    ManagerCSVExportView,
    ManagerDashboardView,
    MarkNotificationsReadView,
    NewsroomView,
    NotificationListView,
    SyncLiveNewsView,
)

app_name = "dashboard"

urlpatterns = [
    path("learner/", LearnerDashboardView.as_view(), name="learner"),
    path("manager/", ManagerDashboardView.as_view(), name="manager"),
    path("manager/action/", ManagerActionView.as_view(), name="manager_action"),
    path("manager/export-csv/", ManagerCSVExportView.as_view(), name="export_csv"),
    path("notifications/", NotificationListView.as_view(), name="notifications"),
    path("notifications/read/", MarkNotificationsReadView.as_view(), name="notifications_read"),
    path("newsroom/", NewsroomView.as_view(), name="newsroom"),
    path("newsroom/sync/", SyncLiveNewsView.as_view(), name="newsroom_sync"),
]
