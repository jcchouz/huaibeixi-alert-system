from __future__ import annotations

import random
from dataclasses import replace
from datetime import datetime

import pytest

from app.domain.alert_types import (
    ALERT_CATEGORY_DATA,
    ALERT_CATEGORY_DEVICE,
    ALERT_TYPE_OFFLINE,
    ALERT_TYPE_OOR,
    ALERT_TYPE_STUCK,
    ALERT_TYPE_THRESHOLD,
)
from tools.random_alert_writer import (
    RealThreshold,
    StatTarget,
    build_parser,
    floor_window_start,
    generate_alert,
    generate_statistics_rows,
    initial_alert_delay,
    load_real_thresholds,
    out_of_range_value,
    parse_alert_types,
    parse_offline_sensors,
    select_due_alert_group,
    select_offline_sensors,
    threshold_triggers,
)


def make_rule() -> RealThreshold:
    return RealThreshold(
        threshold_id="threshold-1",
        sensor_no="accl-01",
        channel="x",
        instrument_id="daq-01",
        alert_function=1,
        physical_quantity="加速度",
        frequency="100Hz",
        level1_upper=1.6,
        level1_lower=-1.6,
        level2_upper=1.8,
        level2_lower=-1.8,
        level3_upper=2.0,
        level3_lower=-2.0,
        range_min=-19.6133,
        range_max=19.6133,
    )


def test_parse_alert_types_preserves_standard_order() -> None:
    parsed = parse_alert_types(f"{ALERT_TYPE_OOR},{ALERT_TYPE_THRESHOLD}")

    assert parsed == (ALERT_TYPE_THRESHOLD, ALERT_TYPE_OOR)
    with pytest.raises(Exception, match="不支持"):
        parse_alert_types("未知预警")


def test_parse_offline_sensors_requires_exactly_three_unique_sensors() -> None:
    assert parse_offline_sensors("accl-01, accl-02, accl-03") == (
        "accl-01",
        "accl-02",
        "accl-03",
    )
    with pytest.raises(Exception, match="恰好指定三个"):
        parse_offline_sensors("accl-01,accl-02")


def test_default_intervals_use_ten_minutes_and_one_hour() -> None:
    args = build_parser().parse_args([])

    assert args.alert_interval_seconds == 600.0
    assert args.offline_interval_seconds == 3600.0
    assert args.station is None
    assert args.offline_sensors is None
    assert args.skip_statistics is False

    alert_only_args = build_parser().parse_args(["--skip-statistics"])
    assert alert_only_args.skip_statistics is True


def test_due_alert_group_prefers_offline_when_both_are_due() -> None:
    assert select_due_alert_group({"offline": 5.0, "data": 5.0}, 5.0) == "offline"
    assert select_due_alert_group({"offline": 10.0, "data": 5.0}, 6.0) == "data"
    assert select_due_alert_group({"offline": 10.0, "data": 20.0}, 6.0) is None


def test_initial_alert_delay_respects_previous_alert_time() -> None:
    current = datetime(2026, 12, 22, 13, 50, 0)

    assert initial_alert_delay(None, current, 600.0) == 0.0
    assert initial_alert_delay(
        datetime(2026, 12, 22, 13, 45, 0),
        current,
        600.0,
    ) == 300.0
    assert initial_alert_delay(
        datetime(2026, 12, 22, 12, 0, 0),
        current,
        600.0,
    ) == 0.0


def test_select_offline_sensors_uses_only_loaded_rules() -> None:
    rules = [
        make_rule(),
        replace(make_rule(), sensor_no="sensor-b"),
        replace(make_rule(), sensor_no="sensor-c"),
    ]

    assert select_offline_sensors(rules) == (
        "accl-01",
        "sensor-b",
        "sensor-c",
    )


def test_load_real_thresholds_filters_by_station() -> None:
    captured: dict[str, object] = {}

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, query, params):
            captured["query"] = query
            captured["params"] = params

        def fetchall(self):
            return [
                {
                    "threshold_id": "threshold-1",
                    "sensor_no": "hbxz-sensor",
                    "channel": "x",
                    "instrument_id": "hbxz-instrument",
                    "alert_function": 1,
                    "physical_quantity": "加速度",
                    "frequency": "1",
                    "level1_upper": 1.6,
                    "level1_lower": -1.6,
                    "level2_upper": 1.8,
                    "level2_lower": -1.8,
                    "level3_upper": 2.0,
                    "level3_lower": -2.0,
                    "range_min": -19.6,
                    "range_max": 19.6,
                }
            ]

    class FakeConnection:
        def cursor(self, cursor_factory=None):
            captured["cursor_factory"] = cursor_factory
            return FakeCursor()

    rules = load_real_thresholds(FakeConnection(), "淮北西站")

    assert captured["params"] == ("淮北西站", "淮北西站")
    assert "JOIN public.t_station AS st" in str(captured["query"])
    assert "LOWER(BTRIM(st.name))" in str(captured["query"])
    assert [rule.sensor_no for rule in rules] == ["hbxz-sensor"]


def test_threshold_triggers_use_real_rule_bounds() -> None:
    rule = make_rule()
    triggers = threshold_triggers(rule, random.Random(1))

    assert {level for level, _ in triggers} == {1, 2, 3}
    assert any(value > rule.level3_upper for level, value in triggers if level == 3)
    assert any(value < rule.level3_lower for level, value in triggers if level == 3)


@pytest.mark.parametrize(
    ("alert_type", "category"),
    (
        (ALERT_TYPE_THRESHOLD, ALERT_CATEGORY_DATA),
        (ALERT_TYPE_STUCK, ALERT_CATEGORY_DATA),
        (ALERT_TYPE_OOR, ALERT_CATEGORY_DATA),
        (ALERT_TYPE_OFFLINE, ALERT_CATEGORY_DEVICE),
    ),
)
def test_generate_alert_uses_existing_real_channel(
    alert_type: str,
    category: int,
) -> None:
    alert = generate_alert(make_rule(), alert_type, random.Random(2))

    assert alert.alert_type == alert_type
    assert alert.alert_category == category
    assert alert.sensor_no == "accl-01"
    assert alert.channel == "x"
    assert alert.threshold_id == "threshold-1"


def test_out_of_range_value_is_outside_real_physical_range() -> None:
    rule = make_rule()
    value = out_of_range_value(rule, random.Random(3))

    assert value < rule.range_min or value > rule.range_max


def test_floor_window_start_aligns_one_and_ten_minutes() -> None:
    value = datetime(2026, 11, 27, 14, 59, 42)

    assert floor_window_start(value, 1) == datetime(2026, 11, 27, 14, 59)
    assert floor_window_start(value, 10) == datetime(2026, 11, 27, 14, 50)


@pytest.mark.parametrize(("period_type", "minutes"), (("1m", 1), ("10m", 10)))
def test_generate_statistics_rows_covers_every_real_target(
    period_type: str,
    minutes: int,
) -> None:
    targets = [
        StatTarget("sensor-a", "x", -10.0, 10.0),
        StatTarget("sensor-b", "temperature", 0.0, 50.0),
    ]
    window_start = datetime(2026, 11, 27, 14, 50)

    rows = generate_statistics_rows(
        targets,
        period_type=period_type,
        minutes=minutes,
        window_start=window_start,
        rng=random.Random(4),
    )

    assert len(rows) == len(targets)
    assert {(row[1], row[2]) for row in rows} == {
        ("sensor-a", "x"),
        ("sensor-b", "temperature"),
    }
    assert {row[3] for row in rows} == {period_type}
    assert {row[4] for row in rows} == {window_start}
    assert all(row[6] <= row[7] <= row[5] for row in rows)
