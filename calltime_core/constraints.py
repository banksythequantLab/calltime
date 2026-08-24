"""Deterministic schedule validation.

Gemini proposes replans; this module is the gatekeeper. A plan the checker
rejects never reaches the 1st AD. Rules implemented (deliberately a subset —
see README for what's out of scope):

  1. Cast availability   — no scene on a date its cast is unavailable
  2. Location window     — scenes shot only inside the location's window
  3. Weather             — no EXT scene at a weather-exposed location on a
                           date with an active WEATHER disruption there
  4. Location closure    — no scene at a location with a LOCATION disruption
  5. Turnaround          — >= MIN_TURNAROUND_HOURS between est. wrap and the
                           next day's general call
  6. Day length          — soft: > MAX_DAY_HOURS flags overtime (meal-penalty
                           risk) but does not invalidate the plan
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .models import DisruptionEvent, DisruptionType, IntExt, Production, ShootDay

MIN_TURNAROUND_HOURS = 10.0
MAX_DAY_HOURS = 12.0


@dataclass
class Violation:
    rule: str
    day: str          # ISO date
    detail: str
    hard: bool = True


@dataclass
class ValidationReport:
    violations: list[Violation] = field(default_factory=list)

    @property
    def hard_violations(self) -> list[Violation]:
        return [v for v in self.violations if v.hard]

    @property
    def warnings(self) -> list[Violation]:
        return [v for v in self.violations if not v.hard]

    @property
    def ok(self) -> bool:
        return not self.hard_violations


def validate(
    production: Production,
    days: list[ShootDay],
    disruptions: list[DisruptionEvent] = (),
) -> ValidationReport:
    report = ValidationReport()
    disruptions = list(disruptions)

    for sd in days:
        iso = sd.date.isoformat()
        scenes = [production.scenes[sid] for sid in sd.scene_ids]

        # 1. cast availability
        for scene in scenes:
            for cid in scene.cast_ids:
                member = production.cast[cid]
                if sd.date in member.unavailable:
                    report.violations.append(Violation(
                        rule="cast_availability", day=iso,
                        detail=f"Scene {scene.id}: {member.name} (#{cid}) unavailable {iso}",
                    ))

        # 2. location window
        for scene in scenes:
            loc = production.locations[scene.location_id]
            if not (loc.available_from <= sd.date <= loc.available_to):
                report.violations.append(Violation(
                    rule="location_window", day=iso,
                    detail=f"Scene {scene.id}: {loc.name} not available on {iso}",
                ))

        # 3 & 4. disruptions
        for ev in disruptions:
            if ev.on_date != sd.date:
                continue
            for scene in scenes:
                loc = production.locations[scene.location_id]
                if (
                    ev.type is DisruptionType.WEATHER
                    and ev.location_id == scene.location_id
                    and scene.int_ext is IntExt.EXT
                    and loc.weather_exposed
                ):
                    report.violations.append(Violation(
                        rule="weather", day=iso,
                        detail=f"Scene {scene.id} is EXT at {loc.name}: {ev.detail}",
                    ))
                if ev.type is DisruptionType.LOCATION and ev.location_id == scene.location_id:
                    report.violations.append(Violation(
                        rule="location_closed", day=iso,
                        detail=f"Scene {scene.id}: {loc.name} unavailable — {ev.detail}",
                    ))
                if ev.type is DisruptionType.CAST and ev.cast_id in scene.cast_ids:
                    report.violations.append(Violation(
                        rule="cast_disruption", day=iso,
                        detail=f"Scene {scene.id}: cast #{ev.cast_id} — {ev.detail}",
                    ))

        # 6. day length (soft)
        length = production.day_length_hours(sd)
        if length > MAX_DAY_HOURS:
            report.violations.append(Violation(
                rule="day_length", day=iso, hard=False,
                detail=f"Estimated {length:.1f}h shooting day (> {MAX_DAY_HOURS:.0f}h): overtime / meal-penalty risk",
            ))

    # 5. turnaround between consecutive days
    ordered = sorted(days, key=lambda d: d.date)
    for prev, nxt in zip(ordered, ordered[1:]):
        wrap = production.wrap_estimate(prev)
        next_call = datetime.combine(nxt.date, nxt.general_call)
        gap = (next_call - wrap).total_seconds() / 3600.0
        if gap < MIN_TURNAROUND_HOURS:
            report.violations.append(Violation(
                rule="turnaround", day=nxt.date.isoformat(),
                detail=(
                    f"Only {gap:.1f}h between est. wrap {wrap:%m-%d %H:%M} and "
                    f"{next_call:%m-%d %H:%M} call (min {MIN_TURNAROUND_HOURS:.0f}h)"
                ),
            ))

    return report
