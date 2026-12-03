"""DRF JSON API endpoints: /api/gaps/, /api/recommendations/, /api/quizzes/."""
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assessments.services import compute_readiness_score, compute_user_gaps
from apps.quizzes.models import Quiz
from apps.recommender.services import recommend_courses


class GapListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        gaps = compute_user_gaps(request.user)
        return Response(
            {
                "username": request.user.username,
                "role": request.user.job_role.name if request.user.job_role else None,
                "readiness_percent": compute_readiness_score(request.user),
                "gaps": [
                    {
                        "competency_id": g.competency.id,
                        "competency": g.competency.name,
                        "category": g.competency.category,
                        "required_level": g.required_level,
                        "current_level": g.current_level,
                        "gap": g.gap,
                        "gap_percent": g.gap_percent,
                        "severity": g.severity,
                    }
                    for g in gaps
                ],
            }
        )


class RecommendationListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        recs = recommend_courses(request.user, top_n=6)
        return Response(
            {
                "recommendations": [
                    {
                        "course_id": r.course.id,
                        "title": r.course.title,
                        "provider": r.course.provider,
                        "url": r.course.url,
                        "duration_hours": r.course.duration_hours,
                        "difficulty": r.course.difficulty,
                        "score": r.score,
                        "reason": r.reason,
                        "target_competency": r.target_competency.name if r.target_competency else None,
                        "gap_value": r.gap_value,
                    }
                    for r in recs
                ]
            }
        )


class QuizListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        quizzes = Quiz.objects.filter(status=Quiz.Status.APPROVED).select_related("competency")
        return Response(
            {
                "quizzes": [
                    {
                        "id": q.id,
                        "title": q.title,
                        "competency": q.competency.name,
                        "difficulty": q.difficulty,
                        "created_by_ai": q.created_by_ai,
                        "question_count": q.questions.count(),
                    }
                    for q in quizzes
                ]
            }
        )
