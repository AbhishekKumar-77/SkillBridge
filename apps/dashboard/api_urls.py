from django.urls import path
from .api_views import GapListAPIView, QuizListAPIView, RecommendationListAPIView

urlpatterns = [
    path("gaps/", GapListAPIView.as_view(), name="api_gaps"),
    path("recommendations/", RecommendationListAPIView.as_view(), name="api_recommendations"),
    path("quizzes/", QuizListAPIView.as_view(), name="api_quizzes"),
]
