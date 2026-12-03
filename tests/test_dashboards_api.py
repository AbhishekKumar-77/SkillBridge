"""Unit tests for Phase 7: Learner/Manager Dashboards, CSV export, and DRF APIs."""
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.assessments.models import LevelSource
from apps.assessments.services import record_level
from apps.competencies.models import Competency, Role, RoleCompetency
from apps.courses.models import Course, CourseCompetency
from apps.quizzes.models import Quiz


class DashboardAndAPITests(TestCase):
    def setUp(self):
        self.role = Role.objects.create(name="Section Officer")
        self.comp = Competency.objects.create(
            name="Digital Literacy", description="e-Office skills", category="FUNCTIONAL"
        )
        RoleCompetency.objects.create(role=self.role, competency=self.comp, required_level=4)
        self.course = Course.objects.create(
            title="e-Office Mastery", description="Paperless workflows", duration_hours=2.0, difficulty=2
        )
        CourseCompetency.objects.create(course=self.course, competency=self.comp, level_covered=4)
        self.quiz = Quiz.objects.create(
            competency=self.comp, title="e-Office Quiz", difficulty=2, status=Quiz.Status.APPROVED
        )

        self.learner = User.objects.create_user(
            username="l1", password="Password123!", role_type=User.RoleType.LEARNER, job_role=self.role, department="IT"
        )
        record_level(self.learner, self.comp, 2.0, LevelSource.SELF)

        self.manager = User.objects.create_user(
            username="m1", password="Password123!", role_type=User.RoleType.MANAGER, department="IT"
        )

    def test_learner_dashboard_and_manager_rbac(self):
        self.client.force_login(self.learner)
        self.assertEqual(self.client.get(reverse("dashboard:learner")).status_code, 200)
        self.assertEqual(self.client.get(reverse("dashboard:manager")).status_code, 403)

    def test_manager_dashboard_and_csv_export(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse("dashboard:manager")).status_code, 200)
        csv_resp = self.client.get(reverse("dashboard:export_csv"))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("text/csv", csv_resp["Content-Type"])
        self.assertIn(b"Digital Literacy", csv_resp.content)

    def test_drf_api_endpoints(self):
        self.client.force_login(self.learner)
        gaps_resp = self.client.get(reverse("api_gaps"))
        self.assertEqual(gaps_resp.status_code, 200)
        self.assertEqual(gaps_resp.json()["gaps"][0]["gap"], 2.0)

        rec_resp = self.client.get(reverse("api_recommendations"))
        self.assertEqual(rec_resp.status_code, 200)
        self.assertEqual(len(rec_resp.json()["recommendations"]), 1)

        quiz_resp = self.client.get(reverse("api_quizzes"))
        self.assertEqual(quiz_resp.status_code, 200)
        self.assertEqual(len(quiz_resp.json()["quizzes"]), 1)
