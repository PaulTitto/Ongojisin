"""Early-warning crisis detection over a rolling window."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

from . import store
from .config import AppSettings


def _neg_ratio(posts: list[dict]) -> float:
    return sum(1 for p in posts if p["sentiment"] == "negative") / len(posts) if posts else 0.0


def detect(s: AppSettings) -> dict:
    now = datetime.now(timezone.utc)
    w = timedelta(minutes=s.crisis_window_minutes)
    recent = store.posts_between(now - w)
    baseline = store.posts_between(now - w * 7, now - w)

    ratio, base_ratio = _neg_ratio(recent), _neg_ratio(baseline)
    enough = len(recent) >= s.crisis_min_posts
    spike = bool(baseline) and base_ratio > 0 and ratio >= base_ratio * s.crisis_spike_factor
    high = ratio >= s.crisis_negative_threshold

    level = "normal"
    if enough and high and spike:
        level = "critical"
    elif enough and (high or spike):
        level = "warning"

    emotions = Counter(e for p in recent if p["sentiment"] == "negative" for e in p["emotions"] if e != "netral")
    top = [e for e, _ in emotions.most_common(3)]
    messages = {
        "critical": "Lonjakan sentimen negatif terdeteksi — segera tindak lanjuti.",
        "warning": "Sentimen negatif meningkat — pantau dan siapkan respons.",
        "normal": "Sentimen dalam batas normal.",
    }
    return {
        "level": level,
        "message": messages[level],
        "window_minutes": s.crisis_window_minutes,
        "recent_posts": len(recent),
        "negative_ratio": round(ratio, 3),
        "baseline_negative_ratio": round(base_ratio, 3),
        "top_negative_emotions": top,
        "checked_at": now.isoformat(),
    }
