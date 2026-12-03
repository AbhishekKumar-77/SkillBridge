"""Thin views for Personalized Recommendations and Learning Path."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.views import View

from .services import build_learning_path, recommend_courses


class RecommendationListView(LoginRequiredMixin, View):
    template_name = "recommender/recommendations.html"

    def get(self, request):
        if not request.user.job_role:
            messages.info(request, "Select a job role in your profile for personalized recommendations.")
            return redirect("accounts:profile")
        recs = recommend_courses(request.user, top_n=6)
        return render(request, self.template_name, {"recommendations": recs})


class LearningPathView(LoginRequiredMixin, View):
    template_name = "recommender/learning_path.html"

    def get(self, request):
        if not request.user.job_role:
            messages.info(request, "Select a job role in your profile to generate your learning path.")
            return redirect("accounts:profile")
        path_data = build_learning_path(request.user)
        return render(request, self.template_name, path_data)
