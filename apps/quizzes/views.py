"""Thin views for Quiz List, AI Generation, Approval Queue, Taking, and Results."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from apps.accounts.mixins import ManagerRequiredMixin
from apps.competencies.models import Competency
from .models import AttemptAnswer, Option, Quiz, QuizAttempt
from .services import QuizGeneratorService, evaluate_and_update_level, pick_adaptive_difficulty


class QuizListView(LoginRequiredMixin, View):
    template_name = "quizzes/quiz_list.html"

    def get(self, request):
        quizzes = (
            Quiz.objects.filter(status=Quiz.Status.APPROVED)
            .select_related("competency", "course")
            .prefetch_related("questions")
        )
        competencies = Competency.objects.all()
        recent_attempts = (
            QuizAttempt.objects.filter(user=request.user, finished_at__isnull=False)
            .select_related("quiz", "quiz__competency")[:5]
        )
        return render(
            request,
            self.template_name,
            {
                "quizzes": quizzes,
                "competencies": competencies,
                "recent_attempts": recent_attempts,
            },
        )


class GenerateAIQuizView(LoginRequiredMixin, View):
    def post(self, request):
        comp_id = request.POST.get("competency_id")
        competency = get_object_or_404(Competency, pk=comp_id)
        difficulty = pick_adaptive_difficulty(request.user, competency)
        # Managers/Admins can publish directly or review; Learners submit to DRAFT queue
        status = Quiz.Status.APPROVED if request.user.is_manager else Quiz.Status.DRAFT
        service = QuizGeneratorService()
        quiz = service.generate_quiz(
            competency=competency,
            difficulty=difficulty,
            num_questions=3,
            status=status,
        )
        if status == Quiz.Status.APPROVED:
            messages.success(request, f"Generated and published AI quiz: '{quiz.title}'.")
            return redirect("quizzes:list")
        messages.info(
            request,
            f"AI quiz '{quiz.title}' generated as DRAFT for Manager/Admin approval.",
        )
        return redirect("quizzes:list")


class QuizApprovalView(ManagerRequiredMixin, View):
    template_name = "quizzes/quiz_approval.html"

    def get(self, request):
        drafts = (
            Quiz.objects.filter(status=Quiz.Status.DRAFT)
            .select_related("competency")
            .prefetch_related("questions__options")
        )
        approved = Quiz.objects.filter(status=Quiz.Status.APPROVED).select_related("competency")[:10]
        return render(
            request,
            self.template_name,
            {"drafts": drafts, "approved_quizzes": approved},
        )

    def post(self, request):
        quiz_id = request.POST.get("quiz_id")
        action = request.POST.get("action")
        quiz = get_object_or_404(Quiz, pk=quiz_id)
        if action == "approve":
            quiz.status = Quiz.Status.APPROVED
            quiz.save(update_fields=["status"])
            from apps.accounts.models import User
            from apps.dashboard.models import Notification
            from apps.dashboard.services import create_notification

            for learner in User.objects.filter(role_type=User.RoleType.LEARNER):
                create_notification(
                    user=learner,
                    title=f"New AI Quiz Approved: {quiz.title}",
                    message=f"Test your {quiz.competency.name} skills now.",
                    category=Notification.Category.QUIZ,
                    link_url=f"/quizzes/{quiz.pk}/take/",
                )
            messages.success(request, f"Approved '{quiz.title}' — now live for learners.")
        elif action == "reject":
            title = quiz.title
            quiz.delete()
            messages.warning(request, f"Deleted draft quiz '{title}'.")
        return redirect("quizzes:approval")


class QuizTakeView(LoginRequiredMixin, View):
    template_name = "quizzes/quiz_take.html"

    def get(self, request, pk):
        quiz = get_object_or_404(
            Quiz.objects.prefetch_related("questions__options"),
            pk=pk,
            status=Quiz.Status.APPROVED,
        )
        return render(request, self.template_name, {"quiz": quiz})

    def post(self, request, pk):
        quiz = get_object_or_404(
            Quiz.objects.prefetch_related("questions__options"),
            pk=pk,
            status=Quiz.Status.APPROVED,
        )
        attempt = QuizAttempt.objects.create(user=request.user, quiz=quiz)
        for question in quiz.questions.all():
            opt_id = request.POST.get(f"q_{question.id}")
            selected = None
            is_correct = False
            if opt_id and opt_id.isdigit():
                selected = Option.objects.filter(pk=int(opt_id), question=question).first()
                is_correct = bool(selected and selected.is_correct)
            AttemptAnswer.objects.create(
                attempt=attempt,
                question=question,
                selected_option=selected,
                is_correct=is_correct,
            )

        evaluate_and_update_level(attempt)
        return redirect("quizzes:result", attempt_id=attempt.pk)


class QuizResultView(LoginRequiredMixin, View):
    template_name = "quizzes/quiz_result.html"

    def get(self, request, attempt_id):
        attempt = get_object_or_404(
            QuizAttempt.objects.select_related("quiz", "quiz__competency").prefetch_related(
                "answers__question__options", "answers__selected_option"
            ),
            pk=attempt_id,
            user=request.user,
        )
        gap_reduced = (
            attempt.previous_gap is not None
            and attempt.new_gap is not None
            and attempt.new_gap < attempt.previous_gap
        )
        return render(
            request,
            self.template_name,
            {"attempt": attempt, "gap_reduced": gap_reduced},
        )
