from django.urls import path
from .views import (
    ApplyToJobView,
    CompleteDayAndQuizView,
    CreateStudyPlanView,
    JobApplicantsView,
    JobCreateView,
    JobDetailMatchView,
    JobListView,
    ManageJobsView,
    MySkillsView,
    ResumeSkillExtractView,
    StudyDayNotesView,
    StudyPlanDetailView,
    StudyPlanListView,
)

app_name = "jobs"

urlpatterns = [
    path("", JobListView.as_view(), name="list"),
    path("post/", JobCreateView.as_view(), name="create"),
    path("manage/", ManageJobsView.as_view(), name="manage"),
    path("my-skills/", MySkillsView.as_view(), name="my_skills"),
    path("my-skills/extract-resume/", ResumeSkillExtractView.as_view(), name="extract_resume"),
    path("plans/", StudyPlanListView.as_view(), name="plan_list"),
    path("plans/<int:pk>/", StudyPlanDetailView.as_view(), name="plan_detail"),
    path("plans/day/<int:day_id>/", StudyDayNotesView.as_view(), name="study_day"),
    path("plans/day/<int:day_id>/quiz/", CompleteDayAndQuizView.as_view(), name="complete_day_quiz"),
    path("<int:pk>/", JobDetailMatchView.as_view(), name="detail"),
    path("<int:pk>/apply/", ApplyToJobView.as_view(), name="apply"),
    path("<int:pk>/applicants/", JobApplicantsView.as_view(), name="applicants"),
    path("<int:pk>/plan/", CreateStudyPlanView.as_view(), name="create_plan"),
]
