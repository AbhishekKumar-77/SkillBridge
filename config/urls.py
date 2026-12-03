"""Root URL configuration for SkillBridge."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from apps.dashboard.views import HomeView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", HomeView.as_view(), name="home"),
    path("about/", TemplateView.as_view(template_name="about.html"), name="about"),
    path("accounts/", include("apps.accounts.urls")),
    path("assessments/", include("apps.assessments.urls")),
    path("courses/", include("apps.courses.urls")),
    path("recommendations/", include("apps.recommender.urls")),
    path("quizzes/", include("apps.quizzes.urls")),
    path("dashboard/", include("apps.dashboard.urls")),
    path("jobs/", include("apps.jobs.urls")),
    path("api/", include("apps.dashboard.api_urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
