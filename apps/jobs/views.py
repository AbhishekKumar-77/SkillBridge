"""Thin views for Job Postings, AI Skill Matching, Study Plans, AI Notes, and Skill Profile."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from apps.accounts.mixins import ManagerRequiredMixin
from apps.accounts.models import User
from apps.assessments.models import LevelSource, UserCompetencyLevel
from apps.assessments.services import record_level
from apps.competencies.models import Competency
from .forms import JobPostingForm
from .models import JobApplication, JobPosting, JobSkillRequirement, StudyPlan, StudyPlanDay
from .services import (
    apply_to_job,
    complete_notes_and_create_quiz,
    compute_job_match,
    extract_skills_from_resume,
    extract_text_from_uploaded_resume,
    generate_ai_study_notes,
    generate_study_plan,
    get_job_applicants_leaderboard,
    parse_notes_sections,
)


class JobListView(View):
    template_name = "jobs/job_list.html"

    def get(self, request):
        qs = (
            JobPosting.objects.filter(is_active=True)
            .select_related("posted_by")
            .prefetch_related("requirements__competency")
        )
        q = request.GET.get("q", "").strip()
        job_type = request.GET.get("job_type", "").strip()
        if q:
            qs = qs.filter(
                Q(title__icontains=q)
                | Q(organization__icontains=q)
                | Q(description__icontains=q)
            )
        if job_type in (JobPosting.JobType.TECH, JobPosting.JobType.NON_TECH):
            qs = qs.filter(job_type=job_type)

        jobs = list(qs)
        applied_map = {}
        if request.user.is_authenticated:
            applied_map = {
                app.job_id: app.get_status_display()
                for app in JobApplication.objects.filter(applicant=request.user)
            }

        job_cards = []
        for job in jobs:
            match_pct = None
            missing_cnt = None
            if request.user.is_authenticated:
                summary = compute_job_match(request.user, job)
                match_pct = summary.match_percent
                missing_cnt = len(summary.missing_skills) + len(summary.partial_skills)
            job_cards.append(
                {
                    "job": job,
                    "match_percent": match_pct,
                    "gap_skills_count": missing_cnt,
                    "application_status": applied_map.get(job.id),
                }
            )

        return render(
            request,
            self.template_name,
            {
                "job_cards": job_cards,
                "filters": {"q": q, "job_type": job_type},
            },
        )


class JobCreateView(ManagerRequiredMixin, View):
    template_name = "jobs/job_create.html"

    def get(self, request):
        form = JobPostingForm(
            initial={"closing_date": (timezone.localdate() + timezone.timedelta(days=14))}
        )
        competencies = Competency.objects.all().order_by("category", "name")
        return render(
            request,
            self.template_name,
            {"form": form, "competencies": competencies},
        )

    @transaction.atomic
    def post(self, request):
        form = JobPostingForm(request.POST)
        competencies = list(Competency.objects.all().order_by("category", "name"))
        selected_ids = request.POST.getlist("req_competency")

        if not selected_ids:
            messages.error(request, "Please select at least one required skill/competency for this job.")
            return render(
                request,
                self.template_name,
                {"form": form, "competencies": competencies},
            )

        if form.is_valid():
            job = form.save(commit=False)
            job.posted_by = request.user
            job.save()

            for cid in selected_ids:
                if not cid.isdigit():
                    continue
                comp = Competency.objects.filter(pk=int(cid)).first()
                if not comp:
                    continue
                try:
                    lvl = max(1, min(5, int(request.POST.get(f"req_level_{cid}", 3))))
                except ValueError:
                    lvl = 3
                is_mand = request.POST.get(f"req_mandatory_{cid}") == "on"
                JobSkillRequirement.objects.create(
                    job=job,
                    competency=comp,
                    required_level=lvl,
                    is_mandatory=is_mand,
                )

            messages.success(
                request,
                f"Job '{job.title}' posted! Closing in {job.days_remaining} days.",
            )
            return redirect("jobs:manage")

        return render(
            request,
            self.template_name,
            {"form": form, "competencies": competencies},
        )


class ManageJobsView(ManagerRequiredMixin, View):
    template_name = "jobs/manage_jobs.html"

    def get(self, request):
        jobs = list(
            JobPosting.objects.select_related("posted_by")
            .prefetch_related("requirements__competency")
            .order_by("-created_at")
        )
        learners = list(User.objects.filter(role_type=User.RoleType.LEARNER))
        job_stats = []
        for job in jobs:
            matches = [compute_job_match(u, job).match_percent for u in learners]
            avg_match = round(sum(matches) / len(matches), 1) if matches else 0.0
            ready_count = sum(1 for m in matches if m >= 75.0)
            job_stats.append(
                {
                    "job": job,
                    "avg_match": avg_match,
                    "ready_count": ready_count,
                    "total_candidates": len(learners),
                }
            )
        return render(request, self.template_name, {"job_stats": job_stats})

    def post(self, request):
        job_id = request.POST.get("job_id")
        action = request.POST.get("action")
        job = get_object_or_404(JobPosting, pk=job_id)
        if action == "toggle":
            job.is_active = not job.is_active
            job.save(update_fields=["is_active"])
            messages.info(
                request,
                f"Job '{job.title}' marked as {'Active' if job.is_active else 'Closed'}.",
            )
        return redirect("jobs:manage")


class JobDetailMatchView(View):
    template_name = "jobs/job_detail_match.html"

    def get(self, request, pk):
        job = get_object_or_404(
            JobPosting.objects.select_related("posted_by").prefetch_related("requirements__competency"),
            pk=pk,
        )
        match_summary = None
        existing_plans = []
        suggested_days = 7

        if job.days_remaining > 0:
            suggested_days = min(14, max(3, job.days_remaining))

        if request.user.is_authenticated:
            match_summary = compute_job_match(request.user, job)
            existing_plans = list(
                StudyPlan.objects.filter(user=request.user, job=job).prefetch_related("days")
            )
            application = JobApplication.objects.filter(user=None) if False else JobApplication.objects.filter(
                job=job, applicant=request.user
            ).first()
        else:
            application = None

        return render(
            request,
            self.template_name,
            {
                "job": job,
                "match": match_summary,
                "existing_plans": existing_plans,
                "suggested_days": suggested_days,
                "application": application,
            },
        )


class CreateStudyPlanView(LoginRequiredMixin, View):
    def post(self, request, pk):
        job = get_object_or_404(JobPosting, pk=pk)
        try:
            total_days = int(request.POST.get("total_days", 7))
        except ValueError:
            total_days = 7
        plan = generate_study_plan(request.user, job, total_days)
        messages.success(
            request,
            f"Generated your {plan.total_days}-day topic-wise preparation plan for '{job.title}'!",
        )
        return redirect("jobs:plan_detail", pk=plan.pk)


class StudyPlanListView(LoginRequiredMixin, View):
    template_name = "jobs/plan_list.html"

    def get(self, request):
        plans = (
            StudyPlan.objects.filter(user=request.user)
            .select_related("job")
            .prefetch_related("days")
        )
        return render(request, self.template_name, {"plans": plans})


class StudyPlanDetailView(LoginRequiredMixin, View):
    template_name = "jobs/plan_detail.html"

    def get(self, request, pk):
        plan = get_object_or_404(
            StudyPlan.objects.select_related("job").prefetch_related(
                "days__competency",
                "days__recommended_course",
                "days__linked_quiz",
            ),
            pk=pk,
            user=request.user,
        )
        return render(request, self.template_name, {"plan": plan})


class StudyDayNotesView(LoginRequiredMixin, View):
    template_name = "jobs/study_day.html"

    def get(self, request, day_id):
        day = get_object_or_404(
            StudyPlanDay.objects.select_related(
                "plan", "plan__job", "competency", "recommended_course", "linked_quiz"
            ),
            pk=day_id,
            plan__user=request.user,
        )
        if not day.notes_generated or not day.ai_notes:
            generate_ai_study_notes(day)

        sections = parse_notes_sections(day.ai_notes)
        return render(
            request,
            self.template_name,
            {"day": day, "plan": day.plan, "sections": sections},
        )


class CompleteDayAndQuizView(LoginRequiredMixin, View):
    def post(self, request, day_id):
        day = get_object_or_404(
            StudyPlanDay.objects.select_related("plan", "competency", "recommended_course"),
            pk=day_id,
            plan__user=request.user,
        )
        quiz = complete_notes_and_create_quiz(request.user, day)
        messages.success(
            request,
            f"Day {day.day_number} notes completed! Your AI verification quiz is ready.",
        )
        return redirect("quizzes:take", pk=quiz.pk)


class MySkillsView(LoginRequiredMixin, View):
    template_name = "jobs/my_skills.html"

    def get(self, request):
        competencies = list(Competency.objects.all().order_by("category", "name"))
        user_levels = {
            ul.competency_id: ul.current_level
            for ul in UserCompetencyLevel.objects.filter(user=request.user)
        }
        items = [
            {
                "competency": c,
                "level": round(user_levels.get(c.id, 0.0), 1),
                "int_level": int(round(user_levels.get(c.id, 0.0))),
            }
            for c in competencies
        ]
        return render(request, self.template_name, {"items": items})

    def post(self, request):
        competencies = Competency.objects.all()
        updated = 0
        for comp in competencies:
            raw = request.POST.get(f"skill_{comp.id}")
            if raw is not None:
                try:
                    lvl = max(0.0, min(5.0, float(raw)))
                    record_level(request.user, comp, lvl, source=LevelSource.SELF)
                    updated += 1
                except ValueError:
                    continue
        messages.success(
            request,
            f"Updated {updated} skill levels! Browse Jobs to see your live Match %.",
        )
        return redirect("jobs:list")


class ResumeSkillExtractView(LoginRequiredMixin, View):
    """Extract skills from uploaded PDF/TXT resume or pasted bio text."""

    def post(self, request):
        resume_text = request.POST.get("resume_text", "").strip()
        uploaded = request.FILES.get("resume_file")
        if uploaded:
            try:
                resume_text = extract_text_from_uploaded_resume(uploaded)
            except Exception:
                messages.error(request, "Could not parse the uploaded file. Try a text-based PDF or paste text.")
                return redirect("jobs:my_skills")

        if not resume_text:
            messages.warning(request, "Please upload a resume PDF/TXT or paste your bio text.")
            return redirect("jobs:my_skills")

        extracted = extract_skills_from_resume(request.user, resume_text)
        if extracted:
            summary = ", ".join(f"{e['competency']} (Lvl {e['level']})" for e in extracted[:5])
            messages.success(request, f"AI detected {len(extracted)} skills: {summary}")
        else:
            messages.info(request, "No clear skill keywords detected; adjust sliders manually below.")
        return redirect("jobs:my_skills")


class ApplyToJobView(LoginRequiredMixin, View):
    def post(self, request, pk):
        job = get_object_or_404(JobPosting, pk=pk, is_active=True)
        cover_note = request.POST.get("cover_note", "")
        app = apply_to_job(request.user, job, cover_note=cover_note)
        from apps.dashboard.models import Notification
        from apps.dashboard.services import create_notification

        create_notification(
            user=job.posted_by,
            title=f"New Applicant ({app.match_percent_snapshot}%): {job.title}",
            message=f"{request.user.get_full_name() or request.user.username} applied with {app.verified_skills_count} verified skills.",
            category=Notification.Category.JOB,
            link_url=f"/jobs/{job.pk}/applicants/",
        )
        messages.success(
            request,
            f"Applied to '{job.title}' with your verified skill report ({app.match_percent_snapshot}% match)!",
        )
        return redirect("jobs:detail", pk=job.pk)


class JobApplicantsView(ManagerRequiredMixin, View):
    template_name = "jobs/job_applicants.html"

    def get(self, request, pk):
        job = get_object_or_404(JobPosting.objects.prefetch_related("requirements__competency"), pk=pk)
        leaderboard = get_job_applicants_leaderboard(job)
        return render(
            request,
            self.template_name,
            {"job": job, "leaderboard": leaderboard},
        )

    def post(self, request, pk):
        job = get_object_or_404(JobPosting, pk=pk)
        app = get_object_or_404(JobApplication, pk=request.POST.get("app_id"), job=job)
        new_status = request.POST.get("status")
        if new_status in (JobApplication.Status.SHORTLISTED, JobApplication.Status.REJECTED):
            app.status = new_status
            app.save(update_fields=["status"])
            from apps.dashboard.models import Notification
            from apps.dashboard.services import create_notification

            create_notification(
                user=app.applicant,
                title=f"Application {app.get_status_display()}: {job.title}",
                message=f"Recruiter updated your application status to {app.get_status_display()}.",
                category=Notification.Category.JOB,
                link_url=f"/jobs/{job.pk}/",
            )
            messages.success(request, f"Updated {app.applicant.username} to {app.get_status_display()}.")
        return redirect("jobs:applicants", pk=job.pk)
