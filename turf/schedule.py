from datetime import datetime, timedelta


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
