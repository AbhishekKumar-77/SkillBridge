"""Business logic for Competency Gap Analysis and Level History."""
from dataclasses import dataclass
from typing import Iterable

from django.db import transaction

from apps.competencies.models import Competency, RoleCompetency
from .models import LevelHistory, LevelSource, UserCompetencyLevel


LEVEL_DESCRIPTIONS = {
    1: "Awareness — Basic conceptual familiarity; requires close supervision.",
    2: "Developing — Performs routine tasks with occasional guidance.",
    3: "Proficient — Works independently on standard administrative cases.",
    4: "Advanced — Handles complex policy/operational scenarios and mentors peers.",
    5: "Mastery — Recognized authority; drives systemic improvements.",
}


@dataclass(frozen=True)
class GapResult:
    competency: Competency
    required_level: int
    current_level: float
    gap: float
    gap_percent: float
    severity: str

    @property
    def is_weakness(self) -> bool:
        return self.gap > 0


def classify_severity(gap: float) -> str:
    """Map positive gap magnitude (0..5) to a human-readable severity label."""
    if gap <= 0.5:
        return "Low"
    if gap <= 1.5:
        return "Medium"
    if gap <= 2.5:
        return "High"
    return "Critical"


@transaction.atomic
def record_level(
    user,
    competency: Competency,
    level: float,
    source: str = LevelSource.SELF,
) -> UserCompetencyLevel:
    """Upsert UserCompetencyLevel and append an entry to LevelHistory."""
    clamped = round(max(0.0, min(5.0, float(level))), 2)
    obj, _ = UserCompetencyLevel.objects.update_or_create(
        user=user,
        competency=competency,
        defaults={"current_level": clamped, "source": source},
    )
    LevelHistory.objects.create(
        user=user,
        competency=competency,
        level=clamped,
        source=source,
    )
    return obj


def compute_user_gaps(user) -> list[GapResult]:
    """
    Compute competency gaps for a user based on their assigned job_role.
    Gap = Required level (role) - Current level. Only positive gaps count as weaknesses.
    """
    if not getattr(user, "job_role_id", None):
        return []

    role_reqs: Iterable[RoleCompetency] = (
        RoleCompetency.objects.filter(role_id=user.job_role_id)
        .select_related("competency")
        .order_by("competency__name")
    )
    user_levels = {
        ul.competency_id: ul.current_level
        for ul in UserCompetencyLevel.objects.filter(user=user).only("competency_id", "current_level")
    }

    results: list[GapResult] = []
    for req in role_reqs:
        current = float(user_levels.get(req.competency_id, 0.0))
        raw_gap = req.required_level - current
        positive_gap = round(max(0.0, raw_gap), 2)
        gap_pct = round((positive_gap / req.required_level) * 100.0, 1) if req.required_level > 0 else 0.0
        severity = classify_severity(positive_gap)
        results.append(
            GapResult(
                competency=req.competency,
                required_level=req.required_level,
                current_level=round(current, 2),
                gap=positive_gap,
                gap_percent=gap_pct,
                severity=severity,
            )
        )

    results.sort(key=lambda r: (-r.gap, r.competency.name))
    return results


def compute_readiness_score(user) -> float:
    """Return 0-100% overall role readiness score."""
    gaps = compute_user_gaps(user)
    if not gaps:
        return 0.0
    total_req = sum(g.required_level for g in gaps)
    total_met = sum(min(g.current_level, float(g.required_level)) for g in gaps)
    if total_req <= 0:
        return 0.0
    return round((total_met / total_req) * 100.0, 1)


def get_level_history_series(user) -> dict:
    """Return labels and per-competency datasets for Chart.js progress-over-time line chart."""
    history = (
        LevelHistory.objects.filter(user=user)
        .select_related("competency")
        .order_by("recorded_at")
    )
    if not history.exists():
        return {"labels": [], "datasets": []}

    labels: list[str] = []
    comp_series: dict[str, list[float | None]] = {}
    timestamps = []
    for h in history:
        ts = h.recorded_at.strftime("%d %b %H:%M")
        if ts not in timestamps:
            timestamps.append(ts)
            labels.append(ts)

    for h in history:
        comp_name = h.competency.name
        if comp_name not in comp_series:
            comp_series[comp_name] = [None] * len(labels)
        idx = labels.index(h.recorded_at.strftime("%d %b %H:%M"))
        comp_series[comp_name][idx] = round(h.level, 2)

    palette = ["#00f5ff", "#8b5cf6", "#ec4899", "#22c55e", "#f59e0b", "#38bdf8"]
    datasets = []
    for i, (name, data) in enumerate(comp_series.items()):
        color = palette[i % len(palette)]
        datasets.append(
            {
                "label": name,
                "data": data,
                "borderColor": color,
                "backgroundColor": color,
                "spanGaps": True,
                "tension": 0.3,
            }
        )
    return {"labels": labels, "datasets": datasets}
