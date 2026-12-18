"""Asset observations and timestamp quality rules."""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite

SNAPSHOT = '2026-10-11T10:00:00+08:00'
SOURCE = '合成样例，非企业现场数据'
STAGES = ('组装', '就位', '使用', '检查', '拆除')

def iso_utc(value):
    try:
        parsed = datetime.fromisoformat(value[:-1] + '+00:00' if value.endswith('Z') else value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat(timespec='microseconds')
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None


def finite_observation(value):
    return isinstance(value, (int, float)) and isfinite(value)


def quality(asset, as_of):
    if asset['value'] is None or asset['observed_at'] is None:
        return 'missing'
    if not finite_observation(asset['value']):
        return 'invalid'
    now = datetime.fromisoformat(as_of)
    try:
        age = (now-datetime.fromisoformat(asset['observed_at'])).total_seconds()
    except (TypeError, ValueError):
        return 'invalid'
    if age < 0:
        return 'invalid'
    return 'stale' if age > 600 else 'valid'


def asset_payload(row, snapshot):
    asset = dict(row)
    asset['quality'] = quality(asset, snapshot)
    if not finite_observation(asset['value']):
        asset['value'] = None
    asset['metric'] = '示例温度'
    return asset


