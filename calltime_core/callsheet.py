"""Render a call sheet for one shoot day as plain text.

The Call Sheet Generator agent takes this deterministic skeleton and fills
the judgment-call blocks (notes, advisories, safety reminders) with Gemini.
Facts come from code; prose comes from the model.
"""

from __future__ import annotations

from datetime import date, timedelta

from .models import Production, ShootDay


def render_callsheet(production: Production, sd: ShootDay) -> str:
    scenes = production.scenes_for(sd)
    locs = {s.location_id: production.locations[s.location_id] for s in scenes}
    cast_ids = sorted({c for s in scenes for c in s.cast_ids}, key=int)
    wrap = production.wrap_estimate(sd)
    day_no = sorted(d.date for d in production.days).index(sd.date) + 1
    total = len(production.days)

    lines: list[str] = []
    w = lines.append
    w("=" * 64)
    w(f"{production.title.upper():^64}")
    w(f"{'CALL SHEET — DAY ' + str(day_no) + ' OF ' + str(total):^64}")
    w("=" * 64)
    w(f"DATE: {sd.date:%A, %B %d, %Y}")
    w(f"GENERAL CREW CALL: {sd.general_call:%H:%M}")
    w(f"EST. WRAP: {wrap:%H:%M}")
    w("")
    w("LOCATIONS")
    for loc in locs.values():
        w(f"  {loc.name} — {loc.address}")
    w("")
    w("SCENES")
    w(f"  {'SC':<5}{'SET':<34}{'D/N':<7}{'PGS':<7}CAST")
    for s in scenes:
        w(f"  {s.id:<5}{s.slug:<34}{s.day_night.value:<7}{s.pages:<7}{','.join(s.cast_ids)}")
    w("")
    w("CAST")
    for cid in cast_ids:
        m = production.cast[cid]
        w(f"  #{cid:<4}{m.name:<20}{m.role:<22}CALL {sd.general_call:%H:%M}")
    w("")
    w("DEPARTMENTS")
    for c in production.crew:
        w(f"  {c.department:<20}{c.name}")
    w("=" * 64)
    return "\n".join(lines)


def render_change_notice(
    production: Production, old_day: ShootDay, new_day: ShootDay
) -> str:
    """Factual diff for one day; the Comms Drafter wraps this per-department."""
    old_set = set(old_day.scene_ids)
    new_set = set(new_day.scene_ids)
    added = [production.scenes[s].slug for s in new_day.scene_ids if s not in old_set]
    removed = [production.scenes[s].slug for s in old_day.scene_ids if s not in new_set]
    parts = [f"SCHEDULE CHANGE — {new_day.date:%A %b %d}"]
    if removed:
        parts.append("No longer shooting: " + "; ".join(removed))
    if added:
        parts.append("Now shooting: " + "; ".join(added))
    if not added and not removed:
        parts.append("No change to this day.")
    return "\n".join(parts)
