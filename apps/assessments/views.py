"""Thin views for Self-Assessment Wizard and Competency Gap Report."""
import json
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views import View

from apps.competencies.models import RoleCompetency
from .models import LevelSource, UserCompetencyLevel
from .pdf_service import build_skill_passport_pdf
from .services import (
    LEVEL_DESCRIPTIONS,
    compute_readiness_score,
    compute_user_gaps,
    get_level_history_series,
    record_level,
)


class SelfAssessmentWizardView(LoginRequiredMixin, View):
    template_name = "assessments/wizard.html"

    def get(self, request):
        if not request.user.job_role:
            messages.warning(request, "Please select your Government Job Role in your profile first.")
            return redirect("accounts:profile")

        role_reqs = (
            RoleCompetency.objects.filter(role=request.user.job_role)
            .select_related("competency")
            .order_by("competency__name")
        )
        existing = {
            ul.competency_id: int(round(ul.current_level)) or 1
            for ul in UserCompetencyLevel.objects.filter(user=request.user)
        }
        items = [
            {
                "competency": req.competency,
                "required_level": req.required_level,
                "current_level": existing.get(req.competency_id, 2),
            }
            for req in role_reqs
        ]
        return render(
            request,
            self.template_name,
            {
                "items": items,
                "level_descriptions": LEVEL_DESCRIPTIONS,
                "level_descriptions_json": json.dumps(LEVEL_DESCRIPTIONS),
            },
        )

    def post(self, request):
        if not request.user.job_role:
            return redirect("accounts:profile")

        role_reqs = RoleCompetency.objects.filter(role=request.user.job_role).select_related("competency")
        updated = 0
        for req in role_reqs:
            val = request.POST.get(f"comp_{req.competency_id}")
            if val is not None:
                try:
                    level = max(1, min(5, int(val)))
                    record_level(request.user, req.competency, level, source=LevelSource.SELF)
                    updated += 1
                except ValueError:
                    continue

        messages.success(request, f"Saved self-assessment for {updated} competencies. Here is your Gap Report!")
        return redirect("assessments:gap_report")


class GapReportView(LoginRequiredMixin, View):
    template_name = "assessments/gap_report.html"

    def get(self, request):
        if not request.user.job_role:
            messages.info(request, "Select a job role in your profile to view your competency gap report.")
            return redirect("accounts:profile")

        gaps = compute_user_gaps(request.user)
        weak_areas = [g for g in gaps if g.is_weakness]
        readiness = compute_readiness_score(request.user)
        history_series = get_level_history_series(request.user)

        radar_data = {
            "labels": [g.competency.name for g in gaps],
            "required": [g.required_level for g in gaps],
            "current": [g.current_level for g in gaps],
        }
        bar_data = {
            "labels": [g.competency.name for g in gaps],
            "gaps": [g.gap for g in gaps],
            "severities": [g.severity for g in gaps],
        }

        return render(
            request,
            self.template_name,
            {
                "gaps": gaps,
                "weak_areas": weak_areas,
                "readiness": readiness,
                "radar_json": json.dumps(radar_data),
                "bar_json": json.dumps(bar_data),
                "history_json": json.dumps(history_series),
            },
        )


class ExportGapPDFView(LoginRequiredMixin, View):
    """Download the user's Skill Passport & Competency Gap Report as PDF."""

    def get(self, request):
        pdf_bytes = build_skill_passport_pdf(request.user)
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="skillbridge_passport_{request.user.username}.pdf"'
        return resp
