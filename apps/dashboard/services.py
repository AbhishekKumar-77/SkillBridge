"""Analytics, gamification, notifications, job matching, and team heatmap services."""
from collections import defaultdict

from apps.accounts.models import User
from apps.assessments.models import LevelSource
from apps.assessments.services import compute_readiness_score, compute_user_gaps, record_level
from apps.competencies.models import Competency
from apps.courses.models import Course, Enrollment
from apps.jobs.models import JobApplication, JobPosting, StudyPlan
from apps.jobs.services import compute_job_match
from apps.quizzes.models import Quiz, QuizAttempt
from apps.recommender.services import recommend_courses
from .models import Notification


def create_notification(
    user,
    title: str,
    message: str = "",
    category: str = Notification.Category.SYSTEM,
    link_url: str = "",
) -> Notification:
    """Persist an in-app notification for a user."""
    return Notification.objects.create(
        user=user,
        title=title[:200],
        message=message,
        category=category,
        link_url=link_url[:300],
    )


def assign_course_to_user(manager_user, target_user, course: Course) -> Enrollment:
    """Assign an iGOT Karmayogi course to an employee and notify them."""
    enrollment, _ = Enrollment.objects.update_or_create(
        user=target_user,
        course=course,
        defaults={"status": Enrollment.Status.RECOMMENDED},
    )
    create_notification(
        user=target_user,
        title=f"Course Assigned: {course.title}",
        message=f"Assigned by {manager_user.get_full_name() or manager_user.username} ({course.duration_hours} hrs).",
        category=Notification.Category.COURSE,
        link_url=f"/courses/{course.pk}/",
    )
    return enrollment


def manager_verify_skill(manager_user, target_user, competency: Competency, level: float):
    """Manager verifies or adjusts an employee's competency level and logs LevelHistory."""
    obj = record_level(target_user, competency, level, source=LevelSource.MANAGER)
    create_notification(
        user=target_user,
        title=f"Skill Verified: {competency.name} ({obj.current_level}/5)",
        message=f"Verified by {manager_user.get_full_name() or manager_user.username}.",
        category=Notification.Category.SKILL,
        link_url="/assessments/gaps/",
    )
    return obj


def get_learner_dashboard_data(user) -> dict:
    gaps = compute_user_gaps(user)
    top_gaps = [g for g in gaps if g.is_weakness][:3]
    readiness = compute_readiness_score(user)
    recommendations = recommend_courses(user, top_n=3)
    recent_attempts = list(
        QuizAttempt.objects.filter(user=user, finished_at__isnull=False)
        .select_related("quiz", "quiz__competency")[:5]
    )
    completed_courses = Enrollment.objects.filter(
        user=user, status=Enrollment.Status.COMPLETED
    ).count()

    # Active Study Plans & Top Matched Open Jobs
    study_plans = list(
        StudyPlan.objects.filter(user=user).select_related("job").prefetch_related("days")[:4]
    )
    open_jobs = list(
        JobPosting.objects.filter(is_active=True)
        .prefetch_related("requirements__competency")[:6]
    )
    job_matches = [compute_job_match(user, j) for j in open_jobs]
    job_matches.sort(key=lambda m: (-m.match_percent, m.job.closing_date))
    applied_job_ids = set(
        JobApplication.objects.filter(applicant=user).values_list("job_id", flat=True)
    )

    # Simple gamification: badges & streak
    badges = []
    if gaps:
        badges.append({"name": "Self-Assessed", "icon": "bi-sliders", "color": "info"})
    if study_plans:
        badges.append({"name": "Study Planner", "icon": "bi-calendar2-check", "color": "primary"})
    if any(a.score_percent >= 80 for a in recent_attempts):
        badges.append({"name": "Quiz Ace (80%+)", "icon": "bi-trophy", "color": "warning"})
    if completed_courses >= 1:
        badges.append({"name": "iGOT Finisher", "icon": "bi-award", "color": "success"})
    if readiness >= 80:
        badges.append({"name": "Role Ready", "icon": "bi-shield-check", "color": "primary"})

    streak = min(7, len(recent_attempts) + completed_courses + len(study_plans) + (1 if gaps else 0))

    # Notifications panel (persistent DB notifications + smart tips)
    persistent_notifs = list(Notification.objects.filter(user=user)[:4])
    notifications = [
        {
            "title": n.title,
            "detail": n.message,
            "type": n.category.lower(),
            "is_read": n.is_read,
            "link_url": n.link_url,
        }
        for n in persistent_notifs
    ]
    if not notifications:
        if job_matches:
            top_job = job_matches[0]
            notifications.append(
                {
                    "title": f"Job Match ({top_job.match_percent}%): {top_job.job.title}",
                    "detail": f"Closes in {top_job.job.days_remaining} days — {len(top_job.missing_skills)} missing skills.",
                    "type": "job",
                    "link_url": f"/jobs/{top_job.job.pk}/",
                }
            )
        for rec in recommendations[:2]:
            notifications.append(
                {
                    "title": f"Recommended: {rec.course.title}",
                    "detail": rec.reason,
                    "type": "course",
                    "link_url": f"/courses/{rec.course.pk}/",
                }
            )

    return {
        "readiness": readiness,
        "top_gaps": top_gaps,
        "recommendations": recommendations,
        "recent_attempts": recent_attempts,
        "badges": badges,
        "streak": streak,
        "notifications": notifications,
        "completed_courses": completed_courses,
        "study_plans": study_plans,
        "top_job_matches": job_matches[:3],
        "applied_job_ids": applied_job_ids,
    }


def get_manager_analytics_data() -> dict:
    """Compute team-wide heatmap, average gap per competency, department comparison, and posted jobs summary."""
    learners = list(
        User.objects.filter(role_type=User.RoleType.LEARNER)
        .select_related("job_role")
        .order_by("username")
    )
    competencies = list(Competency.objects.all().order_by("name"))

    heatmap_rows = []
    comp_gap_totals: dict[str, list[float]] = defaultdict(list)
    dept_gap_totals: dict[str, list[float]] = defaultdict(list)

    for u in learners:
        user_gaps = {g.competency.id: g for g in compute_user_gaps(u)}
        cells = []
        for c in competencies:
            g = user_gaps.get(c.id)
            if g:
                cells.append({
                    "competency_id": c.id,
                    "competency": c.name,
                    "gap": g.gap,
                    "current": g.current_level,
                })
                comp_gap_totals[c.name].append(g.gap)
                dept_name = u.department or "Unassigned"
                dept_gap_totals[dept_name].append(g.gap)
            else:
                cells.append({
                    "competency_id": c.id,
                    "competency": c.name,
                    "gap": None,
                    "current": None,
                })
        heatmap_rows.append({"user": u, "cells": cells})

    avg_comp_gaps = []
    for c_name, vals in comp_gap_totals.items():
        avg = round(sum(vals) / len(vals), 2) if vals else 0.0
        avg_comp_gaps.append({"name": c_name, "avg_gap": avg})
    avg_comp_gaps.sort(key=lambda x: -x["avg_gap"])

    dept_comparison = []
    for dept, vals in dept_gap_totals.items():
        avg = round(sum(vals) / len(vals), 2) if vals else 0.0
        dept_comparison.append({"department": dept, "avg_gap": avg})
    dept_comparison.sort(key=lambda x: -x["avg_gap"])

    active_jobs = list(
        JobPosting.objects.filter(is_active=True)
        .prefetch_related("requirements__competency")
        .order_by("closing_date")[:5]
    )

    all_courses = list(Course.objects.filter(is_active=True).order_by("title"))

    return {
        "learners": learners,
        "competencies": competencies,
        "heatmap_rows": heatmap_rows,
        "avg_comp_gaps": avg_comp_gaps,
        "dept_comparison": dept_comparison,
        "top_training_needs": avg_comp_gaps[:4],
        "active_jobs": active_jobs,
        "all_courses": all_courses,
    }
