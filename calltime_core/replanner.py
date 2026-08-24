"""Deterministic replanner: given disruptions, propose valid alternate plans.

Strategy (simple on purpose — correctness and explainability over cleverness):

  1. Find the disrupted day(s): days whose current scenes violate a rule.
  2. Candidate moves, tried in order of increasing disruption to the plan:
       a. SWAP    — exchange the disrupted day's scenes with a later day's
                    scenes, if both days validate after the swap.
       b. PUSH    — shift the disrupted day's scenes to the first free/last
                    day and pull everything after it forward one slot.
  3. Every candidate full schedule is run through constraints.validate with
     the same disruption list; only plans with zero hard violations survive.
  4. Survivors are scored: fewer days changed beats more, fewer overtime
     warnings beats more, earlier resolution beats later.

Gemini's Schedule Optimizer agent calls this via a tool and then *explains*
the ranked options to the AD — it never invents an unvalidated schedule.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .constraints import ValidationReport, validate
from .models import DisruptionEvent, Production, ShootDay


@dataclass
class ReplanOption:
    label: str                       # e.g. "Swap Day 12 with Day 14"
    days: list[ShootDay]
    days_changed: list[str]          # ISO dates that differ from current plan
    warnings: list[str] = field(default_factory=list)
    score: float = 0.0

    def summary(self) -> dict:
        return {
            "label": self.label,
            "days_changed": self.days_changed,
            "warnings": self.warnings,
            "score": round(self.score, 2),
            "plan": [
                {"date": d.date.isoformat(), "scenes": list(d.scene_ids)}
                for d in self.days
            ],
        }


def _diff_days(a: list[ShootDay], b: list[ShootDay]) -> list[str]:
    by_date = {d.date: d for d in a}
    changed = []
    for day in b:
        cur = by_date.get(day.date)
        if cur is None or cur.scene_ids != day.scene_ids:
            changed.append(day.date.isoformat())
    return sorted(changed)


def _score(option: ReplanOption, report: ValidationReport) -> float:
    # Lower is better.
    return (
        len(option.days_changed) * 1.0
        + len(report.warnings) * 0.5
    )


def find_disrupted_days(
    production: Production, disruptions: list[DisruptionEvent]
) -> list[str]:
    """ISO dates whose *current* schedule breaks under the disruptions."""
    report = validate(production, production.days, disruptions)
    return sorted({v.day for v in report.hard_violations})


def propose_replans(
    production: Production,
    disruptions: list[DisruptionEvent],
    max_options: int = 3,
) -> list[ReplanOption]:
    current = [d.copy() for d in production.days]
    baseline = validate(production, current, disruptions)
    if baseline.ok:
        return []  # nothing to fix

    disrupted = {v.day for v in baseline.hard_violations}
    options: list[ReplanOption] = []

    ordered = sorted(range(len(current)), key=lambda i: current[i].date)
    disrupted_idx = [i for i in ordered if current[i].date.isoformat() in disrupted]

    # a. SWAP with each other day
    for i in disrupted_idx:
        for j in ordered:
            if j == i:
                continue
            candidate = [d.copy() for d in current]
            candidate[i].scene_ids, candidate[j].scene_ids = (
                list(candidate[j].scene_ids),
                list(candidate[i].scene_ids),
            )
            report = validate(production, candidate, disruptions)
            if report.ok:
                di, dj = current[i].date, current[j].date
                opt = ReplanOption(
                    label=f"Swap {di:%b %d} with {dj:%b %d}",
                    days=candidate,
                    days_changed=_diff_days(current, candidate),
                    warnings=[w.detail for w in report.warnings],
                )
                opt.score = _score(opt, report)
                options.append(opt)

    # b. PUSH disrupted scenes onto the end as a new/extra day slot
    for i in disrupted_idx:
        candidate = [d.copy() for d in current]
        pushed = candidate[i].scene_ids
        candidate[i] = ShootDay(candidate[i].date, [], candidate[i].general_call)
        last = max(candidate, key=lambda d: d.date)
        from datetime import timedelta

        new_day = ShootDay(last.date + timedelta(days=1), list(pushed))
        candidate.append(new_day)
        report = validate(production, candidate, disruptions)
        if report.ok:
            opt = ReplanOption(
                label=f"Push {current[i].date:%b %d} scenes to {new_day.date:%b %d} (schedule extends 1 day)",
                days=candidate,
                days_changed=_diff_days(current, candidate),
                warnings=[w.detail for w in report.warnings]
                + ["Extends the schedule by one day — cost impact"],
            )
            # pushing is worse than swapping: penalize
            opt.score = _score(opt, report) + 5.0
            options.append(opt)

    options.sort(key=lambda o: o.score)
    return options[:max_options]
