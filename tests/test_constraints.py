from datetime import date

from calltime_core import store
from calltime_core.constraints import validate
from calltime_core.models import DisruptionEvent, DisruptionType


def test_seed_schedule_is_valid():
    p = store.load_production()
    report = validate(p, p.days)
    assert report.ok, [v.detail for v in report.hard_violations]


def test_weather_disruption_breaks_ext_day_only():
    p = store.load_production()
    # Rain at Harbor Dock (L1) on Sep 8 — the EXT dock day
    ev = DisruptionEvent(
        type=DisruptionType.WEATHER,
        on_date=date(2026, 9, 8),
        detail="NWS: 90% rain, 30mph gusts",
        location_id="L1",
        source="parallel-search",
    )
    report = validate(p, p.days, [ev])
    assert not report.ok
    broken_days = {v.day for v in report.hard_violations}
    assert broken_days == {"2026-09-08"}
    # Same storm doesn't break the INT cannery day
    assert "2026-09-07" not in broken_days


def test_weather_does_not_break_interior_location():
    p = store.load_production()
    ev = DisruptionEvent(
        type=DisruptionType.WEATHER,
        on_date=date(2026, 9, 7),
        detail="Rain",
        location_id="L2",  # stage interior, weather_exposed=False
        source="test",
    )
    report = validate(p, p.days, [ev])
    assert report.ok


def test_cast_unavailability_detected():
    p = store.load_production()
    # Mara Quinn (#1) is unavailable 2026-09-11; move a #1 scene there
    from calltime_core.models import ShootDay

    days = [d.copy() for d in p.days]
    days[0] = ShootDay(date(2026, 9, 11), ["7"], days[0].general_call)
    report = validate(p, days)
    assert any(v.rule == "cast_availability" for v in report.hard_violations)


def test_location_window_detected():
    p = store.load_production()
    from calltime_core.models import ShootDay

    days = [d.copy() for d in p.days]
    # Ferry Terminal (L4) opens Sep 8; scene 22 on Sep 7 is out of window
    days[0] = ShootDay(date(2026, 9, 7), ["22"], days[0].general_call)
    report = validate(p, days)
    assert any(v.rule == "location_window" for v in report.hard_violations)


def test_turnaround_violation_detected():
    p = store.load_production()
    from datetime import time

    from calltime_core.models import ShootDay

    days = [d.copy() for d in p.days]
    # Stack a long day on Sep 8 wrapping late, then an 05:00 call Sep 9
    days[1] = ShootDay(date(2026, 9, 8), ["4", "5", "12"], time(14, 0))
    days[2] = ShootDay(date(2026, 9, 9), ["9"], time(5, 0))
    report = validate(p, days)
    assert any(v.rule == "turnaround" for v in report.hard_violations)
