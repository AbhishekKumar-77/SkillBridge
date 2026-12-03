from django.urls import path
from .views import LearningPathView, RecommendationListView

app_name = "recommender"

urlpatterns = [
    path("", RecommendationListView.as_view(), name="list"),
    path("learning-path/", LearningPathView.as_view(), name="learning_path"),
]
