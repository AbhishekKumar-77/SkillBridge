"""Unit tests for Phase 3: Gap Calculation Engine."""
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.assessments.models import LevelHistory, LevelSource
from apps.assessments.services import classify_severity, compute_readiness_score, compute_user_gaps, record_level
from apps.competencies.models import Competency, Role, RoleCompetency


class GapEngineTests(TestCase):
    def setUp(self):
        self.role = Role.objects.create(name="Test Officer", description="Test role")
        self.c1 = Competency.objects.create(name="RTI Law", description="RTI rules", category="DOMAIN")
        self.c2 = Competency.objects.create(name="e-Office", description="Digital office", category="FUNCTIONAL")
        RoleCompetency.objects.create(role=self.role, competency=self.c1, required_level=5)
        RoleCompetency.objects.create(role=self.role, competency=self.c2, required_level=3)
        self.user = User.objects.create_user(username="u1", password="Password123!", job_role=self.role)

    def test_positive_gap_only_and_ranking(self):
        record_level(self.user, self.c1, 2.0, LevelSource.SELF)
        record_level(self.user, self.c2, 4.0, LevelSource.SELF)  # exceeds required 3 -> gap should be 0

        gaps = compute_user_gaps(self.user)
        self.assertEqual(len(gaps), 2)
        self.assertEqual(gaps[0].competency, self.c1)
        self.assertEqual(gaps[0].gap, 3.0)
        self.assertEqual(gaps[0].severity, "Critical")
        self.assertEqual(gaps[1].competency, self.c2)
        self.assertEqual(gaps[1].gap, 0.0)
        self.assertFalse(gaps[1].is_weakness)

    def test_severity_classification(self):
        self.assertEqual(classify_severity(0.0), "Low")
        self.assertEqual(classify_severity(0.5), "Low")
        self.assertEqual(classify_severity(1.2), "Medium")
        self.assertEqual(classify_severity(2.0), "High")
        self.assertEqual(classify_severity(3.0), "Critical")

    def test_readiness_and_history_logged(self):
        record_level(self.user, self.c1, 2.5, LevelSource.SELF)
        record_level(self.user, self.c2, 3.0, LevelSource.SELF)
        self.assertEqual(LevelHistory.objects.filter(user=self.user).count(), 2)
        readiness = compute_readiness_score(self.user)
        # (2.5 + 3.0) / (5 + 3) = 5.5 / 8 = 68.8%
        self.assertEqual(readiness, 68.8)

    def test_gap_report_view(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("assessments:gap_report"))
        self.assertEqual(resp.status_code, 200)
