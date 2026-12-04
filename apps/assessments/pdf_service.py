"""Generate a clean vector PDF Skill Passport & Competency Gap Report using ReportLab."""
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.assessments.models import UserCompetencyLevel
from apps.assessments.services import compute_readiness_score, compute_user_gaps
from apps.recommender.services import recommend_courses


def build_skill_passport_pdf(user) -> bytes:
    """Build a downloadable PDF Skill Passport for an Employee / Job Seeker."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="SkillBridge Skill Passport")
    styles = getSampleStyleSheet()
    elements = []

    full_name = user.get_full_name().strip() or user.username
    role_name = user.job_role.name if user.job_role else "Not Assigned"
    readiness = compute_readiness_score(user)

    elements.append(Paragraph("SkillBridge — Mission Karmayogi Skill Passport", styles["Title"]))
    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(
            f"<b>Officer / Candidate:</b> {full_name} ({user.username})<br/>"
            f"<b>Department / Org:</b> {user.department or 'N/A'} | "
            f"<b>Designation:</b> {user.designation or 'N/A'}<br/>"
            f"<b>Target Role:</b> {role_name} | <b>Overall Readiness:</b> {readiness}%",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 16))

    # Competency Gap Table
    elements.append(Paragraph("Competency Gap & Verification Breakdown", styles["Heading2"]))
    elements.append(Spacer(1, 6))

    gaps = compute_user_gaps(user)
    sources = {
        ul.competency_id: ul.get_source_display()
        for ul in UserCompetencyLevel.objects.filter(user=user)
    }

    rows = [["Competency", "Category", "Current", "Required", "Gap", "Severity", "Source"]]
    if gaps:
        for g in gaps:
            rows.append(
                [
                    g.competency.name[:32],
                    g.competency.get_category_display(),
                    f"{g.current_level:.1f}",
                    str(g.required_level),
                    f"{g.gap:.1f}",
                    g.severity,
                    sources.get(g.competency.id, "Not Rated"),
                ]
            )
    else:
        for ul in UserCompetencyLevel.objects.filter(user=user).select_related("competency"):
            rows.append(
                [
                    ul.competency.name[:32],
                    ul.competency.get_category_display(),
                    f"{ul.current_level:.1f}",
                    "—",
                    "—",
                    "—",
                    ul.get_source_display(),
                ]
            )

    table = Table(rows, colWidths=[150, 68, 45, 50, 38, 52, 78])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1d4ed8")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(table)
    elements.append(Spacer(1, 16))

    # Top Recommended iGOT Courses
    recs = recommend_courses(user, top_n=4)
    if recs:
        elements.append(Paragraph("Recommended iGOT Karmayogi Courses", styles["Heading2"]))
        elements.append(Spacer(1, 6))
        for idx, rec in enumerate(recs, start=1):
            elements.append(
                Paragraph(
                    f"<b>{idx}. {rec.course.title}</b> ({rec.course.duration_hours} hrs) — {rec.reason}",
                    styles["Normal"],
                )
            )
            elements.append(Spacer(1, 4))

    doc.build(elements)
    return buf.getvalue()
