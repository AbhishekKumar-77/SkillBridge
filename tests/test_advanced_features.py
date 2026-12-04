"""Unit tests for the 4 advanced upgrades:
1. JobApplication & Applicant Leaderboard
2. Rich Markdown rendering & PDF Skill Passport export
3. AI Resume Skill Extractor
4. Persistent Notifications & Manager Course Assignment / Skill Verification
"""
from datetime import timedelta
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.assessments.models import LevelSource, UserCompetencyLevel
from apps.assessments.services import record_level
from apps.competencies.models import Competency, Role, RoleCompetency
from apps.courses.models import Course, Enrollment
from apps.dashboard.models import Notification
from apps.jobs.models import JobApplication, JobPosting, JobSkillRequirement
from apps.jobs.services import extract_skills_from_resume, get_job_applicants_leaderboard
from apps.jobs.templatetags.markdown_extras import render_markdown


class AdvancedFeaturesTests(TestCase):
    def setUp(self):
        self.role = Role.objects.create(name="Section Officer")
        self.c_py = Competency.objects.create(
            name="Python & Django Backend",
            description="Python, Django ORM, views, and backend APIs",
            category="DOMAIN",
        )
        self.c_sql = Competency.objects.create(
            name="SQL & Database Design",
            description="PostgreSQL, SQL queries, and database schema design",
            category="DOMAIN",
        )
        RoleCompetency.objects.create(role=self.role, competency=self.c_py, required_level=4)

        self.course = Course.objects.create(
            title="Full-Stack Python & Django",
            description="Django engineering course",
            duration_hours=4.0,
            difficulty=3,
        )
        self.manager = User.objects.create_user(
            username="mgr1", password="Password123!", role_type=User.RoleType.MANAGER
        )
        self.seeker = User.objects.create_user(
            username="seek1", password="Password123!", role_type=User.RoleType.LEARNER, job_role=self.role
        )
        self.job = JobPosting.objects.create(
            posted_by=self.manager,
            title="Backend Developer",
            organization="NIC",
            job_type=JobPosting.JobType.TECH,
            closing_date=timezone.localdate() + timedelta(days=10),
            description="Django & SQL role",
        )
        JobSkillRequirement.objects.create(
            job=self.job, competency=self.c_py, required_level=4, is_mandatory=True
        )

    def test_apply_and_recruiter_leaderboard_and_shortlist_notification(self):
        record_level(self.seeker, self.c_py, 4.0, LevelSource.QUIZ)
        self.client.force_login(self.seeker)
        resp = self.client.post(reverse("jobs:apply", kwargs={"pk": self.job.pk}))
        self.assertEqual(resp.status_code, 302)
        app = JobApplication.objects.get(job=self.job, applicant=self.seeker)
        self.assertEqual(app.match_percent_snapshot, 100.0)
        self.assertEqual(app.verified_skills_count, 1)

        # Manager sees leaderboard and shortlists -> sends Notification to seeker
        self.client.force_login(self.manager)
        lb_resp = self.client.get(reverse("jobs:applicants", kwargs={"pk": self.job.pk}))
        self.assertEqual(lb_resp.status_code, 200)
        board = get_job_applicants_leaderboard(self.job)
        self.assertEqual(len(board), 1)
        self.assertEqual(board[0]["verified_count"], 1)

        self.client.post(
            reverse("jobs:applicants", kwargs={"pk": self.job.pk}),
            {"app_id": app.id, "status": JobApplication.Status.SHORTLISTED},
        )
        app.refresh_from_db()
        self.assertEqual(app.status, JobApplication.Status.SHORTLISTED)
        self.assertTrue(
            Notification.objects.filter(user=self.seeker, category=Notification.Category.JOB).exists()
        )

    def test_markdown_rendering_and_pdf_passport_export(self):
        rendered = render_markdown("**Bold** <script>alert(1)</script>\n- Item 1")
        self.assertIn("<strong>Bold</strong>", rendered)
        self.assertNotIn("<script>", rendered)

        record_level(self.seeker, self.c_py, 3.0, LevelSource.SELF)
        self.client.force_login(self.seeker)
        pdf_resp = self.client.get(reverse("assessments:export_pdf"))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF"))

    def test_resume_skill_extraction_updates_levels(self):
        resume_text = (
            "Senior developer with 4 years of Python, Django, ORM, REST APIs, "
            "PostgreSQL, SQL queries, and database schema design."
        )
        extracted = extract_skills_from_resume(self.seeker, resume_text)
        self.assertGreaterEqual(len(extracted), 1)
        self.assertTrue(
            UserCompetencyLevel.objects.filter(user=self.seeker, competency=self.c_py).exists()
        )

    def test_manager_verify_skill_and_assign_course_notifications(self):
        self.client.force_login(self.manager)
        self.client.post(
            reverse("dashboard:manager_action"),
            {
                "action": "verify_skill",
                "user_id": self.seeker.id,
                "competency_id": self.c_py.id,
                "level": "4.5",
            },
        )
        ul = UserCompetencyLevel.objects.get(user=self.seeker, competency=self.c_py)
        self.assertEqual(ul.current_level, 4.5)
        self.assertEqual(ul.source, LevelSource.MANAGER)

        self.client.post(
            reverse("dashboard:manager_action"),
            {
                "action": "assign_course",
                "user_id": self.seeker.id,
                "course_id": self.course.id,
            },
        )
        self.assertTrue(
            Enrollment.objects.filter(
                user=self.seeker, course=self.course, status=Enrollment.Status.RECOMMENDED
            ).exists()
        )
        self.assertEqual(Notification.objects.filter(user=self.seeker).count(), 2)

        # Learner views notifications and marks read
        self.client.force_login(self.seeker)
        self.assertEqual(self.client.get(reverse("dashboard:notifications")).status_code, 200)
        self.client.post(reverse("dashboard:notifications_read"))
        self.assertEqual(Notification.objects.filter(user=self.seeker, is_read=False).count(), 0)

    def test_karmayogi_newsroom_and_manager_publish(self):
        self.client.force_login(self.manager)
        resp = self.client.post(
            reverse("dashboard:newsroom"),
            {
                "title": "KARMApatra Daily AI Brief",
                "edition_label": "DAILY BRIEF • 2026",
                "category": "TECH",
                "accent_theme": "COBALT",
                "summary": "AI updates on iGOT Karmayogi",
                "highlights": "Point A\nPoint B",
                "full_article": "Full article body.",
            },
        )
        self.assertEqual(resp.status_code, 302)
        news_resp = self.client.get(reverse("dashboard:newsroom"))
        self.assertEqual(news_resp.status_code, 200)
        self.assertContains(news_resp, "KARMApatra Daily AI Brief")
        home_resp = self.client.get(reverse("home"))
        self.assertContains(home_resp, "KARMApatra Daily AI Brief")

    def test_live_news_sync_replaces_mock_items(self):
        from unittest.mock import patch
        from apps.dashboard.models import NewsItem
        from apps.dashboard.news_sync import sync_live_daily_news

        NewsItem.objects.create(
            title="Old Mock Item",
            summary="Mock summary",
            highlights="Mock 1",
            full_article="Mock body",
            is_live=False,
        )
        fake_feed = [
            {
                "title": "Live DD News AI Story",
                "source_name": "DD News",
                "source_url": "https://ddnews.gov.in/",
                "category": NewsItem.Category.TECH,
                "published_date": timezone.localdate(),
                "summary": "Live summary",
                "highlights": "Source: DD News\nAI Governance",
                "full_article": "Live article content",
            }
        ]
        with patch("apps.dashboard.news_sync.fetch_rss_items", return_value=fake_feed):
            count = sync_live_daily_news(force=True)
        self.assertGreaterEqual(count, 1)
        self.assertFalse(NewsItem.objects.filter(title="Old Mock Item").exists())
        self.assertTrue(NewsItem.objects.filter(title="Live DD News AI Story", is_live=True).exists())
