"""Thin views for Learner Dashboard, Manager Dashboard, and CSV Export."""
import csv
import json

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from apps.accounts.mixins import ManagerRequiredMixin
from apps.accounts.models import User
from apps.assessments.services import compute_user_gaps
from apps.competencies.models import Competency, Role
from apps.courses.models import Course
from apps.jobs.models import JobPosting
from .models import NewsItem, Notification
from .news_sync import ensure_todays_live_news, sync_live_daily_news
from .services import (
    assign_course_to_user,
    get_learner_dashboard_data,
    get_manager_analytics_data,
    manager_verify_skill,
)


class HomeView(View):
    """Rich multi-chapter landing page backed by live database stats, jobs, and courses."""

    template_name = "home.html"

    def get(self, request):
        featured_jobs = list(
            JobPosting.objects.filter(is_active=True)
            .prefetch_related("requirements__competency")[:4]
        )
        featured_courses = list(
            Course.objects.filter(is_active=True)
            .prefetch_related("course_competencies__competency")[:3]
        )
        all_comps = list(Competency.objects.all().order_by("category", "name"))
        ensure_todays_live_news()
        news_items = list(NewsItem.objects.filter(is_published=True)[:8])
        return render(
            request,
            self.template_name,
            {
                "featured_jobs": featured_jobs,
                "featured_courses": featured_courses,
                "news_items": news_items,
                "stats": {
                    "competencies": len(all_comps),
                    "courses": Course.objects.filter(is_active=True).count(),
                    "jobs": JobPosting.objects.filter(is_active=True).count(),
                    "roles": Role.objects.count(),
                },
                "behavioral_skills": [c for c in all_comps if c.category == Competency.Category.BEHAVIORAL],
                "functional_skills": [c for c in all_comps if c.category == Competency.Category.FUNCTIONAL],
                "domain_skills": [c for c in all_comps if c.category == Competency.Category.DOMAIN],
            },
        )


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


class ManagerActionView(ManagerRequiredMixin, View):
    """Handle Manager skill verification and direct iGOT course assignment from the Heatmap."""

    def post(self, request):
        action = request.POST.get("action")
        target_user = get_object_or_404(User, pk=request.POST.get("user_id"))

        if action == "assign_course":
            course = get_object_or_404(Course, pk=request.POST.get("course_id"))
            assign_course_to_user(request.user, target_user, course)
            messages.success(
                request,
                f"Assigned '{course.title}' to {target_user.get_full_name() or target_user.username} and notified them.",
            )
        elif action == "verify_skill":
            comp = get_object_or_404(Competency, pk=request.POST.get("competency_id"))
            try:
                lvl = max(0.0, min(5.0, float(request.POST.get("level", 3))))
            except ValueError:
                lvl = 3.0
            manager_verify_skill(request.user, target_user, comp, lvl)
            messages.success(
                request,
                f"Verified {target_user.username}'s {comp.name} at Level {lvl}/5.",
            )
        return redirect("dashboard:manager")


class NotificationListView(LoginRequiredMixin, View):
    template_name = "dashboard/notifications.html"

    def get(self, request):
        notifs = Notification.objects.filter(user=request.user)
        return render(request, self.template_name, {"notifications": notifs})


class MarkNotificationsReadView(LoginRequiredMixin, View):
    def post(self, request):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        messages.info(request, "All notifications marked as read.")
        return redirect(request.META.get("HTTP_REFERER") or "dashboard:notifications")


class NewsroomView(View):
    """Karmayogi-style Daily Newsroom (KARMApatra) with category filter & Manager publishing."""

    template_name = "dashboard/newsroom.html"

    def get(self, request):
        ensure_todays_live_news()
        qs = NewsItem.objects.filter(is_published=True)
        cat = request.GET.get("category", "").strip()
        if cat in dict(NewsItem.Category.choices):
            qs = qs.filter(category=cat)
        return render(
            request,
            self.template_name,
            {
                "news_items": list(qs),
                "selected_category": cat,
                "categories": NewsItem.Category.choices,
                "themes": NewsItem.AccentTheme.choices,
            },
        )

    def post(self, request):
        if not request.user.is_authenticated or not request.user.is_manager:
            messages.error(request, "Only Managers/Recruiters can publish newsroom editions.")
            return redirect("dashboard:newsroom")

        title = request.POST.get("title", "").strip()
        summary = request.POST.get("summary", "").strip()
        highlights = request.POST.get("highlights", "").strip()
        full_article = request.POST.get("full_article", "").strip()
        if not title or not summary:
            messages.error(request, "Title and summary are required.")
            return redirect("dashboard:newsroom")

        NewsItem.objects.create(
            title=title,
            edition_label=request.POST.get("edition_label", "DAILY BRIEF").strip() or "DAILY BRIEF",
            category=request.POST.get("category", NewsItem.Category.GOVERNANCE),
            accent_theme=request.POST.get("accent_theme", NewsItem.AccentTheme.COBALT),
            summary=summary,
            highlights=highlights or summary,
            full_article=full_article or summary,
            source_url=request.POST.get("source_url", "https://igotkarmayogi.gov.in/").strip() or "https://igotkarmayogi.gov.in/",
            created_by=request.user,
            is_published=True,
        )
        messages.success(request, f"Published '{title}' to the Karmayogi Newsroom!")
        return redirect("dashboard:newsroom")


class SyncLiveNewsView(View):
    """Fetch latest live daily news headlines on demand."""

    def post(self, request):
        count = sync_live_daily_news(force=True)
        if count > 0:
            messages.success(request, f"Synced {count} live daily news stories!")
        else:
            messages.info(request, "Could not reach live news feed right now; showing cached stories.")
        return redirect(request.META.get("HTTP_REFERER") or "dashboard:newsroom")
