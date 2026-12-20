"""Canonical game-time helpers using 24-hour HH:MM format and half-open intervals.

LoreLock uses a consistent time representation across all three graph layers:
- External / readable format: 24-hour string ``"HH:MM"`` (``"00:00"`` to ``"23:59"``)
- Internal numeric format: integer minutes since midnight (``0`` to ``1439``)

Interval Semantics:
    All temporal intervals (``WAS_AT``, ``POSSESSES``, ``AUTHORIZED_LIE``) use
    **half-open intervals** ``[t_start, t_end)``:
    - ``t_start`` is INCLUSIVE (``t >= t_start``)
    - ``t_end`` is EXCLUSIVE (``t < t_end``) when provided

    Why half-open?
    Suppose Elena is in the Conservatory from ``[21:30, 22:00)`` and enters the
    Study for ``[22:00, 22:05)``. At exactly ``"22:00"``, she is ONLY in the
    Study—there is no boundary collision between two back-to-back intervals.
"""

from __future__ import annotations

import re

_TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_MAX_MINUTES = 24 * 60 - 1  # 1439 ("23:59")
_END_OF_DAY_EXCLUSIVE = 24 * 60  # 1440 (open upper bound for interval comparisons)


def parse_game_time(value: str | int) -> int:
    """Convert ``"HH:MM"`` or minutes-since-midnight int into an int in ``[0, 1439]``."""
    if isinstance(value, bool):
        raise ValueError(f"Invalid game time: boolean {value!r} is not allowed.")

    if isinstance(value, int):
        if 0 <= value <= _MAX_MINUTES:
            return value
        raise ValueError(
            f"Game time minutes must be between 0 and {_MAX_MINUTES}, got {value}."
        )

    if isinstance(value, str):
        stripped = value.strip()
        match = _TIME_PATTERN.match(stripped)
        if not match:
            raise ValueError(
                f"Invalid game time '{value}'. Expected 24-hour 'HH:MM' format (e.g., '22:15')."
            )
        hours, minutes = int(match.group(1)), int(match.group(2))
        return hours * 60 + minutes

    raise ValueError(f"Unsupported game time type: {type(value).__name__}.")


def format_game_time(minutes: int) -> str:
    """Convert integer minutes since midnight (``0..1439``) into ``"HH:MM"``."""
    if isinstance(minutes, bool) or not isinstance(minutes, int):
        raise ValueError(f"Minutes must be an integer, got {minutes!r}.")
    if not (0 <= minutes <= _MAX_MINUTES):
        raise ValueError(
            f"Minutes must be between 0 and {_MAX_MINUTES}, got {minutes}."
        )
    hours, mins = divmod(minutes, 60)
    return f"{hours:02d}:{mins:02d}"


def normalize_game_time_str(value: str | int) -> str:
    """Validate and return the canonical 24-hour ``"HH:MM"`` string."""
    return format_game_time(parse_game_time(value))


def is_time_in_interval(
    query_time: str | int,
    t_start: str | int,
    t_end: str | int | None = None,
) -> bool:
    """Return True if ``query_time`` lies inside the half-open interval ``[t_start, t_end)``.

    If ``t_end`` is ``None``, the interval extends indefinitely forward from ``t_start``.
    """
    q = parse_game_time(query_time)
    start = parse_game_time(t_start)
    if t_end is None:
        return q >= start

    end = parse_game_time(t_end)
    if end <= start:
        raise ValueError(
            f"Invalid interval [{format_game_time(start)}, {format_game_time(end)}): "
            "t_end must be strictly after t_start."
        )
    return start <= q < end


def intervals_overlap(
    start_a: str | int,
    end_a: str | int | None,
    start_b: str | int,
    end_b: str | int | None,
) -> bool:
    """Return True if half-open intervals ``[start_a, end_a)`` and ``[start_b, end_b)`` overlap.

    Adjacent intervals like ``[21:30, 22:00)`` and ``[22:00, 22:15)`` do NOT overlap.
    """
    sa = parse_game_time(start_a)
    ea = _END_OF_DAY_EXCLUSIVE if end_a is None else parse_game_time(end_a)
    sb = parse_game_time(start_b)
    eb = _END_OF_DAY_EXCLUSIVE if end_b is None else parse_game_time(end_b)

    if ea <= sa:
        raise ValueError(f"Invalid interval A: t_end ({end_a}) must be after t_start ({start_a}).")
    if eb <= sb:
        raise ValueError(f"Invalid interval B: t_end ({end_b}) must be after t_start ({start_b}).")

    return sa < eb and sb < ea
