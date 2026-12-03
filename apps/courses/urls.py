from django.urls import path
from .views import CourseCatalogView, CourseDetailView, EnrollCourseView, UpdateProgressView

app_name = "courses"

urlpatterns = [
    path("", CourseCatalogView.as_view(), name="catalog"),
    path("<int:pk>/", CourseDetailView.as_view(), name="detail"),
    path("<int:pk>/enroll/", EnrollCourseView.as_view(), name="enroll"),
    path("<int:pk>/progress/", UpdateProgressView.as_view(), name="update_progress"),
]
