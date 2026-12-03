"""Unit tests for Dual-Portal Auth, Job Postings, AI Skill Matching, Study Plans, Notes & Quiz Loop."""
from datetime import timedelta
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.assessments.models import LevelSource
from apps.assessments.services import record_level
from apps.competencies.models import Competency
from apps.courses.models import Course, CourseCompetency
from apps.jobs.models import JobPosting, JobSkillRequirement, StudyPlan
from apps.jobs.services import (
    complete_notes_and_create_quiz,
    compute_job_match,
    generate_ai_study_notes,
    generate_study_plan,
)
from apps.quizzes.models import AttemptAnswer
from apps.quizzes.services import evaluate_and_update_level


class JobsAndStudyPlanTests(TestCase):
    def setUp(self):
        self.recruiter = User.objects.create_user(
            username="recruiter1",
            password="Password123!",
            role_type=User.RoleType.MANAGER,
            department="NIC",
        )
        self.seeker = User.objects.create_user(
            username="seeker1",
            password="Password123!",
            role_type=User.RoleType.LEARNER,
            department="General",
        )
        self.c_django = Competency.objects.create(
            name="Python & Django Backend",
            description="Django web framework and ORM",
            category="DOMAIN",
        )
        self.c_sql = Competency.objects.create(
            name="SQL & Database Design",
            description="SQL queries and relational design",
            category="DOMAIN",
        )
        self.course = Course.objects.create(
            title="Full-Stack Python & Django",
            description="Django ORM, views, and SQL optimization",
            duration_hours=4.0,
            difficulty=3,
        )
        CourseCompetency.objects.create(course=self.course, competency=self.c_django, level_covered=5)

        self.job = JobPosting.objects.create(
            posted_by=self.recruiter,
            title="Django Engineer",
            organization="NIC / MeitY",
            job_type=JobPosting.JobType.TECH,
            closing_date=timezone.localdate() + timedelta(days=10),
            description="Build citizen services with Django and SQL.",
        )
        JobSkillRequirement.objects.create(
            job=self.job, competency=self.c_django, required_level=4, is_mandatory=True
        )
        JobSkillRequirement.objects.create(
            job=self.job, competency=self.c_sql, required_level=3, is_mandatory=True
        )

    def test_role_based_login_redirects_and_rbac(self):
        # Recruiter login redirects to manager dashboard
        r_resp = self.client.post(
            reverse("accounts:login"),
            {"username": "recruiter1", "password": "Password123!"},
        )
        self.assertRedirects(r_resp, reverse("dashboard:manager"), fetch_redirect_response=False)
        self.client.logout()

        # Job Seeker login redirects to learner dashboard & cannot post jobs
        s_resp = self.client.post(
            reverse("accounts:login"),
            {"username": "seeker1", "password": "Password123!"},
        )
        self.assertRedirects(s_resp, reverse("dashboard:learner"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("jobs:create")).status_code, 403)

    def test_recruiter_can_post_job_with_skills(self):
        self.client.force_login(self.recruiter)
        resp = self.client.post(
            reverse("jobs:create"),
            {
                "title": "Data Specialist",
                "organization": "NITI Aayog",
                "job_type": JobPosting.JobType.NON_TECH,
                "location": "Delhi",
                "experience_level": "1-3 Years",
                "closing_date": (timezone.localdate() + timedelta(days=15)).isoformat(),
                "description": "Policy analytics role",
                "req_competency": [str(self.c_sql.id)],
                f"req_level_{self.c_sql.id}": "4",
                f"req_mandatory_{self.c_sql.id}": "on",
            },
        )
        self.assertEqual(resp.status_code, 302)
        posted = JobPosting.objects.get(title="Data Specialist")
        self.assertEqual(posted.days_remaining, 15)
        self.assertEqual(posted.requirements.count(), 1)

    def test_job_match_categorizes_matched_partial_missing(self):
        # Seeker has SQL=3 (MATCHED), Django=0 (MISSING)
        record_level(self.seeker, self.c_sql, 3.0, LevelSource.SELF)
        summary = compute_job_match(self.seeker, self.job)
        self.assertEqual(len(summary.matched_skills), 1)
        self.assertEqual(summary.matched_skills[0].competency, self.c_sql)
        self.assertEqual(len(summary.missing_skills), 1)
        self.assertEqual(summary.missing_skills[0].competency, self.c_django)
        # (3 + 0) / (4 + 3) = 42.9%
        self.assertEqual(summary.match_percent, 42.9)

    def test_day_wise_plan_notes_quiz_and_match_improvement(self):
        record_level(self.seeker, self.c_sql, 3.0, LevelSource.SELF)
        before_match = compute_job_match(self.seeker, self.job).match_percent

        plan = generate_study_plan(self.seeker, self.job, total_days=5)
        self.assertEqual(plan.days.count(), 5)
        day1 = plan.days.first()
        self.assertEqual(day1.competency, self.c_django)

        notes = generate_ai_study_notes(day1)
        self.assertIn("Overview", notes)
        self.assertTrue(day1.notes_generated)

        quiz = complete_notes_and_create_quiz(self.seeker, day1)
        day1.refresh_from_db()
        self.assertTrue(day1.is_completed)
        self.assertEqual(day1.linked_quiz, quiz)
        self.assertEqual(quiz.questions.count(), 3)

        # Simulate passing the quiz 100% -> raises Django level -> raises Job Match %
        self.client.force_login(self.seeker)
        post_data = {}
        for q in quiz.questions.all():
            post_data[f"q_{q.id}"] = str(q.options.get(is_correct=True).id)
        resp = self.client.post(reverse("quizzes:take", kwargs={"pk": quiz.pk}), post_data)
        self.assertEqual(resp.status_code, 302)

        after_match = compute_job_match(self.seeker, self.job).match_percent
        self.assertGreater(after_match, before_match)
