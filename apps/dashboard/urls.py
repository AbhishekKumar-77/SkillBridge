from django.urls import path
from .views import LearnerDashboardView, ManagerCSVExportView, ManagerDashboardView

app_name = "dashboard"

urlpatterns = [
    path("learner/", LearnerDashboardView.as_view(), name="learner"),
    path("manager/", ManagerDashboardView.as_view(), name="manager"),
    path("manager/export-csv/", ManagerCSVExportView.as_view(), name="export_csv"),
]
