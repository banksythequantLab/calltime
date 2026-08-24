from datetime import date

from calltime_core import store
from calltime_core.constraints import validate
from calltime_core.models import DisruptionEvent, DisruptionType
from calltime_core.replanner import find_disrupted_days, propose_replans


def _rain_on_dock():
    return DisruptionEvent(
        type=DisruptionType.WEATHER,
        on_date=date(2026, 9, 8),
        detail="NWS: sustained rain and 30mph gusts at Pier 9",
        location_id="L1",
        source="parallel-search",
    )


def test_finds_disrupted_day():
    p = store.load_production()
    assert find_disrupted_days(p, [_rain_on_dock()]) == ["2026-09-08"]


def test_replanner_returns_valid_options():
    p = store.load_production()
    disruptions = [_rain_on_dock()]
    options = propose_replans(p, disruptions)
    assert options, "expected at least one valid replan for the demo scenario"
    for opt in options:
        report = validate(p, opt.days, disruptions)
        assert report.ok, (opt.label, [v.detail for v in report.hard_violations])


def test_best_option_is_a_swap_not_a_push():
    p = store.load_production()
    options = propose_replans(p, [_rain_on_dock()])
    assert "Swap" in options[0].label


def test_no_options_when_schedule_holds():
    p = store.load_production()
    assert propose_replans(p, []) == []


def test_apply_plan_roundtrip():
    p = store.load_production()
    disruptions = [_rain_on_dock()]
    options = propose_replans(p, disruptions)
    plan = options[0].summary()["plan"]
    store.apply_plan(p, plan)
    report = validate(p, p.days, disruptions)
    assert report.ok
