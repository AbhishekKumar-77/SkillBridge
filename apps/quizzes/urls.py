from django.urls import path
from .views import (
    GenerateAIQuizView,
    QuizApprovalView,
    QuizListView,
    QuizResultView,
    QuizTakeView,
)

app_name = "quizzes"

urlpatterns = [
    path("", QuizListView.as_view(), name="list"),
    path("generate/", GenerateAIQuizView.as_view(), name="generate"),
    path("approval/", QuizApprovalView.as_view(), name="approval"),
    path("<int:pk>/take/", QuizTakeView.as_view(), name="take"),
    path("attempt/<int:attempt_id>/result/", QuizResultView.as_view(), name="result"),
]
