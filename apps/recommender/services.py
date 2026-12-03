"""
Personalized iGOT Karmayogi Course Recommender Engine.
Combines:
1. Competency gap magnitude
2. Difficulty fit against user's current level
3. TF-IDF cosine similarity between weak competency descriptions and course text
4. Duration penalty
"""
from dataclasses import dataclass
from typing import Optional

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from apps.assessments.services import GapResult, compute_user_gaps
from apps.competencies.models import Competency
from apps.courses.models import Course, Enrollment


@dataclass(frozen=True)
class CourseRecommendation:
    course: Course
    score: float
    reason: str
    target_competency: Optional[Competency]
    gap_value: float
    similarity: float
    enrollment: Optional[Enrollment] = None


def score_course_for_user(
    course: Course,
    gap_map: dict[int, GapResult],
    tfidf_sim: float,
) -> tuple[float, Optional[GapResult], str]:
    """
    Score a single course for a user given their competency gap map and TF-IDF similarity.
    Returns (final_score, primary_gap_result, human_readable_reason).
    """
    best_gap: Optional[GapResult] = None
    max_gap_contrib = 0.0
    diff_fit = 0.5

    for cc in course.course_competencies.all():
        g = gap_map.get(cc.competency_id)
        if g and g.gap > 0:
            # Weight by gap size and how well the course covers the required level
            coverage_ratio = min(cc.level_covered, g.required_level) / max(g.required_level, 1)
            contrib = g.gap * (0.7 + 0.3 * coverage_ratio)
            if contrib > max_gap_contrib:
                max_gap_contrib = contrib
                best_gap = g
                # Difficulty fit: ideal difficulty is ~ current_level + 1
                ideal_diff = min(5.0, max(1.0, g.current_level + 1.0))
                diff_fit = max(0.0, 1.0 - abs(course.difficulty - ideal_diff) * 0.25)

    # Duration penalty: gentle decay for longer courses
    duration_penalty = min(0.8, course.duration_hours * 0.06)

    # Weighted composite score
    raw_score = (
        (max_gap_contrib * 1.8)
        + (diff_fit * 1.2)
        + (tfidf_sim * 2.0)
        - duration_penalty
    )
    final_score = round(max(0.0, raw_score), 3)

    reasons: list[str] = []
    if best_gap:
        reasons.append(
            f"Closes your {best_gap.competency.name} gap of {best_gap.gap}"
        )
        if diff_fit >= 0.75:
            reasons.append(f"matches your current level ({best_gap.current_level})")
    else:
        reasons.append("Broadens your Mission Karmayogi skill profile")

    if tfidf_sim >= 0.15:
        reasons.append("strong topic match")
    if course.duration_hours <= 3.0:
        reasons.append(f"quick {course.duration_hours}h module")

    return final_score, best_gap, "; ".join(reasons) + "."


def recommend_courses(user, top_n: int = 6) -> list[CourseRecommendation]:
    """Return top N personalized iGOT Karmayogi course recommendations for a user."""
    gaps = compute_user_gaps(user)
    gap_map = {g.competency.id: g for g in gaps}
    weak_gaps = [g for g in gaps if g.gap > 0]

    courses = list(
        Course.objects.filter(is_active=True).prefetch_related("course_competencies__competency")
    )
    if not courses:
        return []

    enrollments = {
        e.course_id: e for e in Enrollment.objects.filter(user=user)
    }

    # Build TF-IDF corpus: [user_weak_profile_text, course_1_text, ..., course_k_text]
    if weak_gaps:
        query_text = " ".join(
            f"{g.competency.name} {g.competency.description}" for g in weak_gaps
        )
    else:
        query_text = "government administration digital governance ethics policy"

    course_texts = [f"{c.title} {c.description}" for c in courses]
    vectorizer = TfidfVectorizer(stop_words="english")
    tfidf_matrix = vectorizer.fit_transform([query_text] + course_texts)
    sims = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()

    recommendations: list[CourseRecommendation] = []
    for idx, course in enumerate(courses):
        sim_val = float(sims[idx])
        score, best_gap, reason = score_course_for_user(course, gap_map, sim_val)
        recommendations.append(
            CourseRecommendation(
                course=course,
                score=score,
                reason=reason,
                target_competency=best_gap.competency if best_gap else None,
                gap_value=best_gap.gap if best_gap else 0.0,
                similarity=round(sim_val, 3),
                enrollment=enrollments.get(course.id),
            )
        )

    recommendations.sort(key=lambda r: (-r.score, -r.gap_value, r.course.duration_hours))
    return recommendations[:top_n]


def build_learning_path(user) -> dict:
    """
    Build an ordered learning path (biggest competency gap first) with estimated total hours.
    """
    recs = recommend_courses(user, top_n=10)
    # Keep courses that target an active gap first, ordered by gap descending
    path_items = [r for r in recs if r.gap_value > 0]
    if not path_items:
        path_items = recs[:4]
    path_items.sort(key=lambda r: (-r.gap_value, -r.score))
    total_hours = round(sum(r.course.duration_hours for r in path_items), 1)
    return {
        "items": path_items,
        "total_hours": total_hours,
        "total_courses": len(path_items),
    }
