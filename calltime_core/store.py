"""Load/save the production. JSON-backed for now.

The interface is deliberately tiny so the demo store can be swapped for
Firestore later (week 2) without touching agents or the replanner.
"""

from __future__ import annotations

import json
from datetime import date, time
from pathlib import Path

from .models import (
    CastMember,
    CrewMember,
    DayNight,
    IntExt,
    Location,
    Production,
    Scene,
    ShootDay,
)

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "seed_production.json"


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _t(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def load_production(path: Path = DATA_PATH) -> Production:
    raw = json.loads(Path(path).read_text())

    scenes = {
        s["id"]: Scene(
            id=s["id"],
            slug=s["slug"],
            int_ext=IntExt(s["int_ext"]),
            day_night=DayNight(s["day_night"]),
            location_id=s["location_id"],
            cast_ids=tuple(s["cast_ids"]),
            pages_eighths=s["pages_eighths"],
            est_hours=s["est_hours"],
        )
        for s in raw["scenes"]
    }
    cast = {
        c["id"]: CastMember(
            id=c["id"],
            name=c["name"],
            role=c["role"],
            unavailable=tuple(_d(x) for x in c.get("unavailable", [])),
        )
        for c in raw["cast"]
    }
    locations = {
        l["id"]: Location(
            id=l["id"],
            name=l["name"],
            address=l["address"],
            available_from=_d(l["available_from"]),
            available_to=_d(l["available_to"]),
            weather_exposed=l.get("weather_exposed", True),
        )
        for l in raw["locations"]
    }
    crew = [CrewMember(**c) for c in raw["crew"]]
    days = [
        ShootDay(
            date=_d(d["date"]),
            scene_ids=list(d["scenes"]),
            general_call=_t(d.get("general_call", "07:00")),
        )
        for d in raw["days"]
    ]

    return Production(
        title=raw["title"],
        days=days,
        scenes=scenes,
        cast=cast,
        locations=locations,
        crew=crew,
        company_move_hours=raw.get("company_move_hours", 1.0),
    )


def apply_plan(production: Production, plan: list[dict]) -> None:
    """Apply an approved replan: [{"date": iso, "scenes": [ids]}, ...]."""
    by_date = {d.date: d for d in production.days}
    for entry in plan:
        d = _d(entry["date"])
        if d in by_date:
            by_date[d].scene_ids = list(entry["scenes"])
        else:
            production.days.append(ShootDay(date=d, scene_ids=list(entry["scenes"])))
    production.days.sort(key=lambda x: x.date)
