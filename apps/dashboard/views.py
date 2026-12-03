"""Thin views for Learner Dashboard, Manager Dashboard, and CSV Export."""
import csv
import json

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import render
from django.views import View

from apps.accounts.mixins import ManagerRequiredMixin
from apps.assessments.services import compute_user_gaps
from .services import get_learner_dashboard_data, get_manager_analytics_data


class LearnerDashboardView(LoginRequiredMixin, View):
    template_name = "dashboard/learner_dashboard.html"

    def get(self, request):
        data = get_learner_dashboard_data(request.user)
        return render(request, self.template_name, data)


class ManagerDashboardView(ManagerRequiredMixin, View):
    template_name = "dashboard/manager_dashboard.html"

    def get(self, request):
        data = get_manager_analytics_data()
        data["comp_chart_json"] = json.dumps(
            {
                "labels": [x["name"] for x in data["avg_comp_gaps"]],
                "values": [x["avg_gap"] for x in data["avg_comp_gaps"]],
            }
        )
        data["dept_chart_json"] = json.dumps(
            {
                "labels": [x["department"] for x in data["dept_comparison"]],
                "values": [x["avg_gap"] for x in data["dept_comparison"]],
            }
        )
        return render(request, self.template_name, data)


class ManagerCSVExportView(ManagerRequiredMixin, View):
    def get(self, request):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="skillbridge_team_gaps.csv"'
        writer = csv.writer(response)
        writer.writerow(["Username", "Department", "Job Role", "Competency", "Required", "Current", "Gap", "Severity"])

        data = get_manager_analytics_data()
        for learner in data["learners"]:
            for g in compute_user_gaps(learner):
                writer.writerow(
                    [
                        learner.username,
                        learner.department,
                        learner.job_role.name if learner.job_role else "",
                        g.competency.name,
                        g.required_level,
                        g.current_level,
                        g.gap,
                        g.severity,
                    ]
                )
        return response
