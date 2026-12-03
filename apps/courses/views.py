"""Thin views for iGOT Karmayogi Course Catalog, Detail, and Enrollment."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import DetailView, ListView

from apps.competencies.models import Competency
from .models import Course, Enrollment


class CourseCatalogView(ListView):
    model = Course
    template_name = "courses/catalog.html"
    context_object_name = "courses"

    def get_queryset(self):
        qs = (
            Course.objects.filter(is_active=True)
            .prefetch_related("course_competencies__competency")
            .distinct()
        )
        q = self.request.GET.get("q", "").strip()
        comp_id = self.request.GET.get("competency", "").strip()
        difficulty = self.request.GET.get("difficulty", "").strip()
        max_hours = self.request.GET.get("max_hours", "").strip()

        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))
        if comp_id.isdigit():
            qs = qs.filter(course_competencies__competency_id=int(comp_id))
        if difficulty.isdigit():
            qs = qs.filter(difficulty=int(difficulty))
        if max_hours:
            try:
                qs = qs.filter(duration_hours__lte=float(max_hours))
            except ValueError:
                pass
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["competencies"] = Competency.objects.all()
        ctx["filters"] = {
            "q": self.request.GET.get("q", ""),
            "competency": self.request.GET.get("competency", ""),
            "difficulty": self.request.GET.get("difficulty", ""),
            "max_hours": self.request.GET.get("max_hours", ""),
        }
        if self.request.user.is_authenticated:
            ctx["enrollments"] = {
                e.course_id: e for e in Enrollment.objects.filter(user=self.request.user)
            }
        else:
            ctx["enrollments"] = {}
        return ctx


class CourseDetailView(DetailView):
    model = Course
    template_name = "courses/detail.html"
    context_object_name = "course"

    def get_queryset(self):
        return Course.objects.prefetch_related("course_competencies__competency")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            ctx["enrollment"] = Enrollment.objects.filter(
                user=self.request.user, course=self.object
            ).first()
        return ctx


class EnrollCourseView(LoginRequiredMixin, View):
    def post(self, request, pk):
        course = get_object_or_404(Course, pk=pk, is_active=True)
        enrollment, created = Enrollment.objects.get_or_create(
            user=request.user,
            course=course,
            defaults={"status": Enrollment.Status.IN_PROGRESS, "progress_percent": 10},
        )
        if not created and enrollment.status == Enrollment.Status.RECOMMENDED:
            enrollment.status = Enrollment.Status.IN_PROGRESS
            enrollment.progress_percent = max(10, enrollment.progress_percent)
            enrollment.save()
        messages.success(request, f"Enrolled in '{course.title}'.")
        return redirect(request.META.get("HTTP_REFERER") or "courses:detail", pk=course.pk)


class UpdateProgressView(LoginRequiredMixin, View):
    def post(self, request, pk):
        course = get_object_or_404(Course, pk=pk)
        enrollment, _ = Enrollment.objects.get_or_create(
            user=request.user,
            course=course,
            defaults={"status": Enrollment.Status.IN_PROGRESS, "progress_percent": 0},
        )
        action = request.POST.get("action", "advance")
        if action == "complete":
            enrollment.progress_percent = 100
            enrollment.status = Enrollment.Status.COMPLETED
            messages.success(request, f"Marked '{course.title}' as completed!")
        else:
            try:
                pct = int(request.POST.get("progress_percent", enrollment.progress_percent + 25))
            except ValueError:
                pct = enrollment.progress_percent + 25
            enrollment.progress_percent = max(0, min(100, pct))
            enrollment.status = (
                Enrollment.Status.COMPLETED
                if enrollment.progress_percent >= 100
                else Enrollment.Status.IN_PROGRESS
            )
            messages.info(request, f"Progress updated to {enrollment.progress_percent}%.")
        enrollment.save()
        return redirect(request.META.get("HTTP_REFERER") or "courses:detail", pk=course.pk)
