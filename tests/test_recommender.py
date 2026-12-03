"""Unit tests for Phase 4: Recommender scoring, TF-IDF matching, and Course Catalog."""
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.assessments.models import LevelSource
from apps.assessments.services import record_level
from apps.competencies.models import Competency, Role, RoleCompetency
from apps.courses.models import Course, CourseCompetency
from apps.recommender.services import build_learning_path, recommend_courses


class RecommenderTests(TestCase):
    def setUp(self):
        self.role = Role.objects.create(name="Procurement Officer")
        self.c_gem = Competency.objects.create(
            name="Public Procurement & GeM",
            description="Managing GeM tenders, L1 buying, and vendor evaluation",
            category="FUNCTIONAL",
        )
        self.c_ethics = Competency.objects.create(
            name="Ethical Governance",
            description="Impartiality and constitutional integrity",
            category="BEHAVIORAL",
        )
        RoleCompetency.objects.create(role=self.role, competency=self.c_gem, required_level=5)
        RoleCompetency.objects.create(role=self.role, competency=self.c_ethics, required_level=4)

        self.user = User.objects.create_user(username="rec_user", password="Password123!", job_role=self.role)
        record_level(self.user, self.c_gem, 1.0, LevelSource.SELF)  # Gap = 4.0
        record_level(self.user, self.c_ethics, 4.0, LevelSource.SELF)  # Gap = 0.0

        self.course_gem = Course.objects.create(
            title="GeM Procurement Mastery",
            description="GeM tenders, L1 buying, SLA enforcement, and vendor evaluation",
            duration_hours=2.5,
            difficulty=2,
        )
        CourseCompetency.objects.create(course=self.course_gem, competency=self.c_gem, level_covered=5)

        self.course_ethics = Course.objects.create(
            title="Ethics in Public Life",
            description="Constitutional integrity and impartiality",
            duration_hours=6.0,
            difficulty=4,
        )
        CourseCompetency.objects.create(course=self.course_ethics, competency=self.c_ethics, level_covered=4)

    def test_gem_course_ranks_first_with_explanation(self):
        recs = recommend_courses(self.user, top_n=2)
        self.assertEqual(len(recs), 2)
        self.assertEqual(recs[0].course, self.course_gem)
        self.assertGreater(recs[0].score, recs[1].score)
        self.assertIn("Public Procurement & GeM", recs[0].reason)

    def test_learning_path_and_views(self):
        path = build_learning_path(self.user)
        self.assertEqual(path["total_courses"], 1)
        self.assertEqual(path["total_hours"], 2.5)

        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("courses:catalog")).status_code, 200)
        self.assertEqual(self.client.get(reverse("recommender:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("recommender:learning_path")).status_code, 200)
