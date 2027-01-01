from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP


def rule_matches_time(starts_at, ends_at, current_time):
    """Return True if current_time falls within [starts_at, ends_at), including overnight bands."""
    if starts_at is not None and ends_at is not None:
        if starts_at < ends_at:
            return starts_at <= current_time < ends_at
        if starts_at > ends_at:
            return current_time >= starts_at or current_time < ends_at
        return True
    if starts_at is not None:
        return current_time >= starts_at
    if ends_at is not None:
        return current_time < ends_at
    return True


def compute_slot_rate(start, end, weekday_rate, weekend_rate, weekend_days, rules):
    """Calculate prorated slot total and 15-minute pricing segments for [start, end)."""
    active_weekend_days = weekend_days or [4, 5]
    cursor = start
    total = Decimal("0")
    segments = []
    while cursor < end:
        segment_end = min(end, cursor + timedelta(minutes=15))
        current_date = cursor.date()
        current_time = cursor.time()
        is_weekend = current_date.weekday() in active_weekend_days
        rate = weekend_rate if is_weekend else weekday_rate
        label = "Weekend" if is_weekend else "Weekday"
        for rule in rules:
            applies = (
                (rule.kind == "date" and rule.play_date == current_date)
                or (rule.kind == "days" and current_date.weekday() in (rule.weekdays or []))
                or (rule.kind == "weekend" and is_weekend)
                or (rule.kind == "weekday" and not is_weekend)
            )
            if applies and rule_matches_time(rule.starts_at, rule.ends_at, current_time):
                rate, label = rule.hourly_rate, rule.label
                break
        minutes = Decimal(str((segment_end - cursor).total_seconds())) / Decimal("60")
        total += Decimal(rate) * minutes / Decimal("60")
        segments.append({"start": cursor.isoformat(), "end": segment_end.isoformat(), "rate": rate, "label": label})
        cursor = segment_end
    return int(total.quantize(Decimal("1"), rounding=ROUND_HALF_UP)), segments


def booking_for_slot(bookings, field_id, cursor, end):
    """Return the first active booking overlapping [cursor, end) for the given field."""
    for booking in bookings:
        if field_id and booking.field_id and booking.field_id != field_id:
            continue
        booked_start = datetime.combine(booking.play_date, booking.start_time)
        booked_end = datetime.combine(
            booking.play_date + timedelta(days=booking.end_day_offset),
            booking.end_time,
        )
        if booked_start < end and booked_end > cursor:
            return booking
    return None


def select_contiguous_slots(slots, play_date, start_time, slot_count, slot_minutes, minimum_minutes=0):
    """Validate and aggregate a contiguous run of open slots starting on play_date at start_time."""
    if slot_count < 1:
        raise ValueError("Choose a valid start time and duration.")
    first = next(
        (i for i, slot in enumerate(slots) if slot["date"] == play_date and slot["start"] == start_time),
        None,
    )
    if first is None:
        first = next((i for i, slot in enumerate(slots) if slot["start"] == start_time), None)
    if first is None:
        raise ValueError("Choose a valid start time and duration.")
    selection = slots[first:first + slot_count]
    if len(selection) != slot_count or any(not slot["available"] for slot in selection):
        raise ValueError("One or more selected slots are unavailable. Please choose another time.")
    for previous, current in zip(selection, selection[1:]):
        previous_end_date = previous.get("end_date") or (previous["date"] + timedelta(days=previous["end_day_offset"]))
        previous_end = datetime.combine(previous_end_date, previous["end"])
        current_start = datetime.combine(current["date"], current["start"])
        if previous_end != current_start:
            raise ValueError("Choose a continuous run of open slots.")
    duration_minutes = slot_count * slot_minutes
    if duration_minutes < (minimum_minutes or 0):
        raise ValueError("This field has a longer minimum booking duration.")
    end_date = selection[-1].get("end_date") or (selection[-1]["date"] + timedelta(days=selection[-1]["end_day_offset"]))
    return {
        "start": datetime.combine(selection[0]["date"], selection[0]["start"]),
        "end": datetime.combine(end_date, selection[-1]["end"]),
        "duration_minutes": duration_minutes,
        "price": sum(slot["price"] for slot in selection),
        "price_snapshot": [segment for slot in selection for segment in slot["price_snapshot"]],
    }
