from django.urls import path
from .views import ExportGapPDFView, GapReportView, SelfAssessmentWizardView

app_name = "assessments"

urlpatterns = [
    path("wizard/", SelfAssessmentWizardView.as_view(), name="wizard"),
    path("gaps/", GapReportView.as_view(), name="gap_report"),
    path("gaps/export-pdf/", ExportGapPDFView.as_view(), name="export_pdf"),
]
