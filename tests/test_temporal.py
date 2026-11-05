from datetime import date

import pytest

from ortida.core.demo import day
from ortida.domain.temporal import DateValue, TemporalValue


@pytest.mark.parametrize("invalid", [
    {}, {"earliest": None, "latest": None, "precision": "day"},
    {"earliest": "2026-09-02", "latest": "2026-09-01", "precision": "range"},
    {"earliest": "2026-09-01", "latest": "2026-09-02", "precision": "day"},
    {"earliest": "2026-09-02", "latest": "2026-09-30", "precision": "month"},
    {"earliest": "2026-01-01", "latest": "2026-12-30", "precision": "year"},
    {"earliest": "2026-01-01", "latest": None, "precision": "unknown"},
    {"earliest": "2026-02-29", "latest": "2026-02-29", "precision": "day"},
    {"earliest": "2026-09-01T00:00:00Z", "latest": "2026-09-01", "precision": "day"},
    {"earliest": True, "latest": True, "precision": "day"},
])
def test_date_value_rejects_invented_precision(invalid):
    with pytest.raises(ValueError):
        DateValue.parse(invalid)


def test_leap_month_preserves_precision_and_possible_vs_definite():
    month = {"earliest": "2024-02-01", "latest": "2024-02-29", "precision": "month"}
    value = TemporalValue.parse({"kind": "event", "event_date": month})
    assert value.matches(date(2024, 2, 29), date(2024, 2, 29))
    assert not value.matches(date(2024, 2, 29), date(2024, 2, 29), definite=True)
    assert value.matches(date(2024, 2, 1), date(2024, 2, 29), definite=True)
    assert DateValue.parse(month).as_dict()["precision"] == "month"


def test_undated_is_never_placed_at_capture_time():
    value = TemporalValue.parse({"kind": "unknown", "explanation": "No event date in source"})
    assert value.bounds() is None
    assert value.matches(None, None)
    assert not value.matches(date(2026, 1, 1), date(2026, 12, 31))
    assert value.matches(date(2026, 1, 1), date(2026, 12, 31), include_undated=True)


@pytest.mark.parametrize("kind,extra", [
    ("unknown", {}), ("event", {}), ("snapshot", {}),
    ("interval", {"start_date": day("2026-09-01")}),
    ("interval", {"start_date": day("2026-09-01"), "end_state": "ongoing_as_of"}),
    ("interval", {"start_date": day("2026-09-01"), "end_state": "known", "end_date": day("2026-08-31")}),
    ("interval", {"start_date": day("2026-09-01"), "end_state": "unknown", "end_date": day("2026-10-01")}),
])
def test_inconsistent_time_shapes_rejected(kind, extra):
    with pytest.raises(ValueError):
        TemporalValue.parse({"kind": kind, **extra})


def test_unknown_interval_end_does_not_prove_later_activity():
    value = TemporalValue.parse({"kind": "interval", "start_date": day("2026-09-01"), "end_state": "unknown"})
    assert value.matches(date(2026, 9, 1), date(2026, 9, 1))
    assert not value.matches(date(2026, 9, 2), date(2026, 9, 30))


def test_ongoing_as_of_is_capped_at_supported_date():
    value = TemporalValue.parse({"kind": "interval", "start_date": day("2026-09-01"), "end_state": "ongoing_as_of", "observed_as_of": day("2026-09-10")})
    assert value.matches(date(2026, 9, 10), date(2026, 9, 10))
    assert not value.matches(date(2026, 9, 11), date(2026, 12, 31))


def test_snapshot_does_not_interpolate_ownership():
    value = TemporalValue.parse({"kind": "snapshot", "as_of_date": day("2026-09-01")})
    assert not value.matches(date(2026, 9, 2), date(2026, 9, 3))


def test_iso_week_date_cannot_masquerade_as_calendar_day():
    with pytest.raises(ValueError, match="calendar dates"):
        DateValue.parse(day("2026-W36-1"))


@pytest.mark.parametrize("data", [
    {"kind": "snapshot", "as_of_date": day("2026-09-01"), "observed_as_of": day("2026-09-02")},
    {"kind": "snapshot", "observed_as_of": day("2026-09-01")},
    {"kind": "interval", "start_date": day("2026-09-01"), "end_state": "ongoing_as_of", "as_of_date": day("2026-09-02")},
    {"kind": "unknown", "explanation": "No date supplied", "end_state": "ongoing_as_of"},
])
def test_ambiguous_or_misplaced_temporal_fields_are_rejected(data):
    with pytest.raises(ValueError):
        TemporalValue.parse(data)


def test_uncertain_interval_guaranteed_bounds_differ():
    value = TemporalValue.parse({"kind": "interval", "start_date": {"earliest": "2026-09-01", "latest": "2026-09-10", "precision": "range"}, "end_state": "known", "end_date": {"earliest": "2026-09-20", "latest": "2026-09-30", "precision": "range"}})
    assert value.matches(date(2026, 9, 5), date(2026, 9, 5))
    assert not value.matches(date(2026, 9, 5), date(2026, 9, 5), definite=True)
    assert value.matches(date(2026, 9, 15), date(2026, 9, 15), definite=True)
