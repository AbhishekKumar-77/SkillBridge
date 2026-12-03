"""Phase 1 smoke tests: custom User model and auth pages."""
from django.test import TestCase
from django.urls import reverse
from apps.accounts.models import User


class Phase1AuthTests(TestCase):
    def test_home_and_about_pages_render(self):
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("about")).status_code, 200)

    def test_register_and_login(self):
        resp = self.client.post(
            reverse("accounts:register"),
            {
                "username": "officer1",
                "first_name": "Aarav",
                "last_name": "Sharma",
                "email": "aarav@gov.in",
                "department": "Ministry of Finance",
                "designation": "Section Officer",
                "password1": "StrongPass!2026",
                "password2": "StrongPass!2026",
            },
        )
        self.assertEqual(resp.status_code, 302)
        user = User.objects.get(username="officer1")
        self.assertTrue(user.is_learner)
        self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 200)
