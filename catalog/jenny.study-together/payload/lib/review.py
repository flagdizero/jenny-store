"""Spaced repetition for Study together, shared with the screen.

Rules: a known card climbs one level and comes back after a longer gap;
a missed card falls back to level 0 and comes back tomorrow.
"""

INTERVALS = (1, 2, 4, 8, 16, 30)


def next_due(today, level, ok):
    """(level, due) after an answer: today is YYYY-MM-DD."""
    from datetime import date, timedelta

    if ok:
        level = min(level + 1, len(INTERVALS) - 1)
    else:
        level = 0
    due = (date.fromisoformat(today) + timedelta(days=INTERVALS[level])).isoformat()
    return level, due


def is_due(today, due):
    return str(due or "") <= str(today)


def streak(today, days):
    """Days in a row with at least one known answer, ending today or yesterday."""
    from datetime import date, timedelta

    seen = set(days)
    if not seen:
        return 0
    day = date.fromisoformat(today)
    if day.isoformat() not in seen:
        day -= timedelta(days=1)
    run = 0
    while day.isoformat() in seen:
        run += 1
        day -= timedelta(days=1)
    return run
