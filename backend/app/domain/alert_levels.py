"""预警等级定义和严重程度辅助函数。"""

from __future__ import annotations

from typing import Any, Dict

LOWEST_ALERT_LEVEL = 1
MIDDLE_ALERT_LEVEL = 2
HIGHEST_ALERT_LEVEL = 3

ALERT_LEVELS = (
    LOWEST_ALERT_LEVEL,
    MIDDLE_ALERT_LEVEL,
    HIGHEST_ALERT_LEVEL,
)

ALERT_LEVEL_INFO: Dict[int, Dict[str, Any]] = {
    LOWEST_ALERT_LEVEL: {
        "label": "一级黄色预警",
        "tag": "L1",
        "color": "#eab308",
        "severity": 1,
    },
    MIDDLE_ALERT_LEVEL: {
        "label": "二级橙色预警",
        "tag": "L2",
        "color": "#f97316",
        "severity": 2,
    },
    HIGHEST_ALERT_LEVEL: {
        "label": "三级红色预警",
        "tag": "L3",
        "color": "#ef4444",
        "severity": 3,
    },
}


def normalize_alert_level(value: Any) -> int:
    """返回合法预警等级，无法识别时回退到最低等级。"""
    try:
        level = int(value)
    except (TypeError, ValueError):
        return LOWEST_ALERT_LEVEL
    return level if level in ALERT_LEVELS else LOWEST_ALERT_LEVEL


def alert_level_info(value: Any) -> Dict[str, Any]:
    """返回预警等级对应的展示信息。"""
    return ALERT_LEVEL_INFO[normalize_alert_level(value)]


def is_more_severe(candidate: Any, current: Any) -> bool:
    """判断候选等级是否高于当前等级；等级数字越大越严重。"""
    return normalize_alert_level(candidate) > normalize_alert_level(current)
