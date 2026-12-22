from __future__ import annotations

from datetime import datetime
from typing import Any

from app.domain.alert_types import (
    ALERT_TYPE_DAQ_OFFLINE,
    ALERT_TYPE_OFFLINE,
    ALERT_TYPE_OOR,
    ALERT_TYPE_STUCK,
    ALERT_TYPE_THRESHOLD,
)
from tools.stress_real_alerts import (
    RealChannel,
    expected_alerts,
    floor_statistics_boundary,
    verify_health,
    verify_statistics,
)


class StatisticsCursor:
    def __init__(self) -> None:
        self.params: tuple[Any, ...] | None = None

    def __enter__(self) -> "StatisticsCursor":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def execute(self, sql: str, params: tuple[Any, ...]) -> None:
        self.params = params

    def fetchall(self) -> list[tuple[Any, ...]]:
        return []


class StatisticsConnection:
    def __init__(self) -> None:
        self.statistics_cursor = StatisticsCursor()

    def cursor(self) -> StatisticsCursor:
        return self.statistics_cursor

    def rollback(self) -> None:
        return None


def test_verify_health_reads_all_statistics_windows() -> None:
    health = {
        "engine": {
            "stationCode": "YHZ",
            "alertTypeSwitches": {
                ALERT_TYPE_THRESHOLD: True,
                ALERT_TYPE_OFFLINE: True,
                ALERT_TYPE_DAQ_OFFLINE: True,
                ALERT_TYPE_STUCK: True,
                ALERT_TYPE_OOR: True,
            },
        },
        "detection": {
            "running": True,
            "windowMinutes": 1,
            "windowMinutesList": [10, 1],
        },
    }

    config = verify_health(health)

    assert config["windowMinutes"] == 1
    assert config["windowMinutesList"] == [1, 10]


def test_statistics_verification_uses_period_aligned_start() -> None:
    connection = StatisticsConnection()

    result = verify_statistics(
        connection,
        [],
        datetime(2026, 10, 29, 17, 23, 30),
        datetime(2026, 10, 29, 17, 24, 30),
        10,
        timeout=0.1,
    )

    assert result["passed"] is True
    assert connection.statistics_cursor.params is not None
    assert connection.statistics_cursor.params[0] == datetime(
        2026,
        10,
        29,
        17,
        20,
    )


def test_floor_statistics_boundary_aligns_to_natural_window() -> None:
    assert floor_statistics_boundary(
        datetime(2026, 10, 29, 17, 29, 59),
        10,
    ) == datetime(2026, 10, 29, 17, 20)


def test_non_threshold_stress_alerts_expect_level_three() -> None:
    channel = RealChannel(
        sensor_no="real-sensor",
        channel="x",
        frequency_hz=1.0,
        instrument_id="real-instrument",
        physical_min=-10.0,
        physical_max=10.0,
        normal_value=0.0,
        threshold_value=9.0,
        threshold_level=3,
        extreme_value=11.0,
        threshold_samples=3,
        oor_samples=3,
        stuck_samples=3,
        offline_timeout_ms=5000.0,
    )

    alerts = expected_alerts([channel])

    assert {
        item.alert_type: item.level
        for item in alerts
        if item.alert_type != ALERT_TYPE_THRESHOLD
    } == {
        ALERT_TYPE_OOR: 3,
        ALERT_TYPE_STUCK: 3,
        ALERT_TYPE_OFFLINE: 3,
        ALERT_TYPE_DAQ_OFFLINE: 3,
    }
