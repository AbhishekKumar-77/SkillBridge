"""Unit tests for Phase 5 & 6: Quiz JSON validation, AI fallback, and Feedback Loop."""
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.assessments.models import LevelHistory, LevelSource, UserCompetencyLevel
from apps.assessments.services import record_level
from apps.competencies.models import Competency, Role, RoleCompetency
from apps.quizzes.models import AttemptAnswer, Quiz, QuizAttempt
from apps.quizzes.services import (
    QuizGeneratorService,
    evaluate_and_update_level,
    validate_quiz_payload,
)


class QuizValidationAndFeedbackTests(TestCase):
    def setUp(self):
        self.role = Role.objects.create(name="Section Officer")
        self.comp = Competency.objects.create(
            name="RTI & Administrative Law",
            description="RTI Act 2005 compliance",
            category="DOMAIN",
        )
        RoleCompetency.objects.create(role=self.role, competency=self.comp, required_level=5)
        self.user = User.objects.create_user(username="q_user", password="Password123!", job_role=self.role)
        record_level(self.user, self.comp, 2.0, LevelSource.SELF)  # initial gap = 3.0

    def test_validate_quiz_payload_rejects_bad_data(self):
        with self.assertRaises(ValueError):
            validate_quiz_payload([])
        # Duplicate options
        with self.assertRaises(ValueError):
            validate_quiz_payload([
                {
                    "text": "Q1?",
                    "explanation": "Exp",
                    "options": [
                        {"text": "Same", "is_correct": True},
                        {"text": "same", "is_correct": False},
                        {"text": "C", "is_correct": False},
                        {"text": "D", "is_correct": False},
                    ],
                }
            ])
        # Two correct options
        with self.assertRaises(ValueError):
            validate_quiz_payload([
                {
                    "text": "Q1?",
                    "explanation": "Exp",
                    "options": [
                        {"text": "A", "is_correct": True},
                        {"text": "B", "is_correct": True},
                        {"text": "C", "is_correct": False},
                        {"text": "D", "is_correct": False},
                    ],
                }
            ])

    def test_ai_generator_retries_and_falls_back_to_offline(self):
        gen = QuizGeneratorService(api_key="fake-key")
        with patch.object(gen, "_call_claude", return_value="not valid json") as mock_call:
            quiz = gen.generate_quiz(self.comp, difficulty=2, num_questions=2, status=Quiz.Status.APPROVED)
            self.assertEqual(mock_call.call_count, 2)  # Retried once
            self.assertEqual(quiz.questions.count(), 2)
            self.assertEqual(quiz.status, Quiz.Status.APPROVED)

    def test_feedback_loop_updates_level_and_reduces_gap(self):
        gen = QuizGeneratorService(api_key="")
        quiz = gen.generate_quiz(self.comp, difficulty=2, num_questions=2, status=Quiz.Status.APPROVED)
        attempt = QuizAttempt.objects.create(user=self.user, quiz=quiz)
        for q in quiz.questions.all():
            correct_opt = q.options.get(is_correct=True)
            AttemptAnswer.objects.create(
                attempt=attempt, question=q, selected_option=correct_opt, is_correct=True
            )

        evaluate_and_update_level(attempt)
        attempt.refresh_from_db()
        self.assertEqual(attempt.score_percent, 100.0)
        self.assertEqual(attempt.previous_gap, 3.0)
        self.assertLess(attempt.new_gap, attempt.previous_gap)
        updated = UserCompetencyLevel.objects.get(user=self.user, competency=self.comp)
        self.assertGreater(updated.current_level, 2.0)
        self.assertEqual(LevelHistory.objects.filter(user=self.user, source=LevelSource.QUIZ).count(), 1)

        self.client.force_login(self.user)
        resp = self.client.get(reverse("quizzes:result", kwargs={"attempt_id": attempt.pk}))
        self.assertEqual(resp.status_code, 200)
