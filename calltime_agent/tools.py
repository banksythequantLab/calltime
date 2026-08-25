"""ADK tool functions bridging the agents to the deterministic core.

State note: this scaffold keeps the working production and the disruption
list in module-level memory — fine for a single-process demo and for
`adk web` development. Week-2 task: move both into the ADK session state /
Firestore so concurrent sessions don't share a stripboard.
"""

from __future__ import annotations

import json
from datetime import date, time
from pathlib import Path

from calltime_core import store
from calltime_core.callsheet import render_callsheet, render_change_notice
from calltime_core.constraints import validate
from calltime_core.models import DisruptionEvent, DisruptionType, ShootDay
from calltime_core.replanner import find_disrupted_days, propose_replans

_STATE_PATH = Path(__file__).resolve().parent.parent / "data" / "state.json"

_production = store.load_production()
_disruptions: list[DisruptionEvent] = []
_pending_options: dict[int, list[dict]] = {}


def _save_state() -> None:
    """Persist working schedule + disruptions so a restart loses nothing."""
    _STATE_PATH.write_text(json.dumps({
        "days": [
            {
                "date": d.date.isoformat(),
                "scenes": list(d.scene_ids),
                "general_call": d.general_call.strftime("%H:%M"),
            }
            for d in _production.days
        ],
        "disruptions": [
            {
                "type": e.type.value,
                "on_date": e.on_date.isoformat(),
                "detail": e.detail,
                "location_id": e.location_id,
                "cast_id": e.cast_id,
                "source": e.source,
            }
            for e in _disruptions
        ],
    }, indent=2))


def _load_state() -> None:
    if not _STATE_PATH.exists():
        return
    raw = json.loads(_STATE_PATH.read_text())
    _production.days = [
        ShootDay(
            date=date.fromisoformat(d["date"]),
            scene_ids=list(d["scenes"]),
            general_call=time(*map(int, d["general_call"].split(":"))),
        )
        for d in raw.get("days", [])
    ]
    _disruptions.clear()
    for e in raw.get("disruptions", []):
        _disruptions.append(DisruptionEvent(
            type=DisruptionType(e["type"]),
            on_date=date.fromisoformat(e["on_date"]),
            detail=e["detail"],
            location_id=e.get("location_id"),
            cast_id=e.get("cast_id"),
            source=e.get("source", "manual"),
        ))


def reset_state() -> dict:
    """Reset to the seed production: fresh schedule, no disruptions."""
    global _production
    _STATE_PATH.unlink(missing_ok=True)
    _production = store.load_production()
    _disruptions.clear()
    _pending_options.clear()
    return {"reset": True, "days": len(_production.days)}


_load_state()


def get_stripboard() -> dict:
    """Return the current shooting schedule (stripboard) and production facts.

    Returns:
        dict with production title, and per-day: date, general call, scene
        details (slug, INT/EXT, cast), estimated day length in hours.
    """
    days = []
    for sd in sorted(_production.days, key=lambda d: d.date):
        days.append({
            "date": sd.date.isoformat(),
            "general_call": sd.general_call.strftime("%H:%M"),
            "est_hours": round(_production.day_length_hours(sd), 1),
            "scenes": [
                {
                    "id": s.id,
                    "slug": s.slug,
                    "int_ext": s.int_ext.value,
                    "location": _production.locations[s.location_id].name,
                    "address": _production.locations[s.location_id].address,
                    "cast": [_production.cast[c].name for c in s.cast_ids],
                }
                for s in _production.scenes_for(sd)
            ],
        })
    return {"title": _production.title, "days": days}


def report_disruption(
    disruption_type: str,
    on_date: str,
    detail: str,
    location_id: str = "",
    cast_id: str = "",
    source: str = "parallel-search",
) -> dict:
    """Record a confirmed disruption event against the schedule.

    Args:
        disruption_type: One of WEATHER, CAST, LOCATION.
        on_date: ISO date (YYYY-MM-DD) the disruption applies to.
        detail: One-sentence description; cite the source URL if web-sourced.
        location_id: Location id (e.g. 'L1') for WEATHER/LOCATION events.
        cast_id: Cast id (e.g. '3') for CAST events.
        source: Where this came from ('parallel-search' or 'manual').

    Returns:
        dict with the recorded event and which scheduled days it now breaks.
    """
    ev = DisruptionEvent(
        type=DisruptionType(disruption_type.upper()),
        on_date=date.fromisoformat(on_date),
        detail=detail,
        location_id=location_id or None,
        cast_id=cast_id or None,
        source=source,
    )
    _disruptions.append(ev)
    _save_state()
    broken = find_disrupted_days(_production, _disruptions)
    return {"recorded": detail, "days_now_broken": broken}


def list_disruptions() -> dict:
    """List all currently recorded disruption events and the days they break."""
    return {
        "disruptions": [
            {
                "type": e.type.value,
                "date": e.on_date.isoformat(),
                "detail": e.detail,
                "location_id": e.location_id,
                "cast_id": e.cast_id,
                "source": e.source,
            }
            for e in _disruptions
        ],
        "days_broken": find_disrupted_days(_production, _disruptions),
    }


def get_replan_options(max_options: int = 3) -> dict:
    """Compute validated replan options for the recorded disruptions.

    Every option returned has already passed the deterministic constraint
    checker (cast availability, location windows, weather, turnaround).
    Present the options to the user with trade-offs; never invent others.

    Args:
        max_options: Maximum number of ranked options to return.

    Returns:
        dict with 'options': ranked list of {option_id, label, days_changed,
        warnings, plan}. Empty list means the current schedule already holds.
    """
    options = propose_replans(_production, _disruptions, max_options=max_options)
    payload = []
    _pending_options.clear()
    for i, opt in enumerate(options, start=1):
        s = opt.summary()
        s["option_id"] = i
        _pending_options[i] = s["plan"]
        payload.append(s)
    return {"options": payload}


def apply_replan(option_id: int) -> dict:
    """Apply a replan option the user has approved.

    Only call this after the user explicitly approves an option.

    Args:
        option_id: The option_id from get_replan_options.

    Returns:
        dict confirming the new schedule and a validation summary.
    """
    plan = _pending_options.get(option_id)
    if plan is None:
        return {"error": f"No pending option {option_id}; call get_replan_options first."}
    old_days = {d.date.isoformat(): d.copy() for d in _production.days}
    store.apply_plan(_production, plan)
    _save_state()
    report = validate(_production, _production.days, _disruptions)
    notices = []
    for sd in _production.days:
        old = old_days.get(sd.date.isoformat())
        if old and old.scene_ids != sd.scene_ids:
            notices.append(render_change_notice(_production, old, sd))
    return {
        "applied": True,
        "hard_violations": [v.detail for v in report.hard_violations],
        "warnings": [v.detail for v in report.warnings],
        "change_notices": notices,
    }


def generate_callsheet(shoot_date: str) -> dict:
    """Render the call sheet for one shoot day from the current schedule.

    Args:
        shoot_date: ISO date (YYYY-MM-DD) of the day to render.

    Returns:
        dict with 'callsheet' (plain-text call sheet). Add production notes
        and safety advisories around it; do not alter the factual blocks.
    """
    sd = _production.day_for(date.fromisoformat(shoot_date))
    if sd is None:
        return {"error": f"No shoot day on {shoot_date}"}
    return {"callsheet": render_callsheet(_production, sd)}


def get_crew_departments() -> dict:
    """List crew departments and members for drafting change notifications."""
    return {
        "crew": [
            {"name": c.name, "department": c.department} for c in _production.crew
        ]
    }
