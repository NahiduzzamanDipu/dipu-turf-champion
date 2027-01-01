import unittest
from datetime import date, datetime, time
from decimal import Decimal
from types import SimpleNamespace

from turf.schedule import booking_for_slot, compute_slot_rate, rule_matches_time, select_contiguous_slots
from turf.utils import parse_bounded_int, parse_coordinate, parse_positive_int, safe_spreadsheet_cell, validate_http_url


class ScheduleHelpersTests(unittest.TestCase):
    def test_booking_for_slot_respects_field_scope_and_overlap(self):
        bookings = [
            SimpleNamespace(field_id=1, play_date=date(2027, 1, 1), start_time=time(18, 0), end_time=time(19, 0), end_day_offset=0),
            SimpleNamespace(field_id=2, play_date=date(2027, 1, 1), start_time=time(19, 30), end_time=time(20, 30), end_day_offset=0),
        ]
        self.assertIsNone(booking_for_slot(bookings, 2, datetime(2027, 1, 1, 18, 0), datetime(2027, 1, 1, 18, 30)))
        matched = booking_for_slot(bookings, 2, datetime(2027, 1, 1, 19, 0), datetime(2027, 1, 1, 20, 0))
        self.assertIs(matched, bookings[1])

    def test_select_contiguous_slots_uses_exact_end_date_across_midnight(self):
        slots = [
            {
                "date": date(2027, 1, 1),
                "end_date": date(2027, 1, 2),
                "start": time(23, 30),
                "end": time(0, 0),
                "end_day_offset": 1,
                "available": True,
                "price": 750,
                "price_snapshot": [{"rate": 1500}],
            },
            {
                "date": date(2027, 1, 2),
                "end_date": date(2027, 1, 2),
                "start": time(0, 0),
                "end": time(0, 30),
                "end_day_offset": 0,
                "available": True,
                "price": 750,
                "price_snapshot": [{"rate": 1500}],
            },
        ]
        quote = select_contiguous_slots(slots, date(2027, 1, 1), time(23, 30), 2, 30, minimum_minutes=60)
        self.assertEqual(quote["start"], datetime(2027, 1, 1, 23, 30))
        self.assertEqual(quote["end"], datetime(2027, 1, 2, 0, 30))
        self.assertEqual(quote["duration_minutes"], 60)
        self.assertEqual(quote["price"], 1500)

    def test_select_contiguous_slots_rejects_gaps_and_short_duration(self):
        slots = [
            {
                "date": date(2027, 1, 1),
                "end_date": date(2027, 1, 1),
                "start": time(17, 0),
                "end": time(17, 30),
                "end_day_offset": 0,
                "available": True,
                "price": 600,
                "price_snapshot": [],
            },
            {
                "date": date(2027, 1, 1),
                "end_date": date(2027, 1, 1),
                "start": time(18, 0),
                "end": time(18, 30),
                "end_day_offset": 0,
                "available": True,
                "price": 600,
                "price_snapshot": [],
            },
        ]
        with self.assertRaises(ValueError):
            select_contiguous_slots(slots, date(2027, 1, 1), time(17, 0), 1, 30, minimum_minutes=60)
        with self.assertRaises(ValueError):
            select_contiguous_slots(slots, date(2027, 1, 1), time(17, 0), 2, 30, minimum_minutes=60)

    def test_rule_matches_time_and_overnight_pricing(self):
        self.assertTrue(rule_matches_time(time(22, 0), time(2, 0), time(23, 30)))
        self.assertTrue(rule_matches_time(time(22, 0), time(2, 0), time(1, 0)))
        self.assertFalse(rule_matches_time(time(22, 0), time(2, 0), time(2, 0)))
        rules = [
            SimpleNamespace(
                kind="weekday",
                play_date=None,
                weekdays=None,
                starts_at=time(22, 0),
                ends_at=time(2, 0),
                hourly_rate=2000,
                label="Late night",
            )
        ]
        # 2027-01-03 is Sunday (weekday), 2027-01-04 is Monday (weekday)
        total, segments = compute_slot_rate(
            datetime(2027, 1, 3, 21, 30),
            datetime(2027, 1, 3, 22, 30),
            weekday_rate=1200,
            weekend_rate=1500,
            weekend_days=[4, 5],
            rules=rules,
        )
        self.assertEqual(total, 1600)
        self.assertEqual([s["label"] for s in segments], ["Weekday", "Weekday", "Late night", "Late night"])


class ExportUtilsTests(unittest.TestCase):
    def test_safe_spreadsheet_cell_neutralizes_formula_prefixes(self):
        self.assertEqual(safe_spreadsheet_cell("=SUM(A1:A2)"), "'=SUM(A1:A2)")
        self.assertEqual(safe_spreadsheet_cell(" +cmd"), "' +cmd")
        self.assertEqual(safe_spreadsheet_cell("-100"), "'-100")
        self.assertEqual(safe_spreadsheet_cell("@user"), "'@user")
        self.assertEqual(safe_spreadsheet_cell("\t=1+1"), "'\t=1+1")
        self.assertEqual(safe_spreadsheet_cell("Friday Night FC"), "Friday Night FC")
        self.assertEqual(safe_spreadsheet_cell(1200), 1200)
        self.assertEqual(safe_spreadsheet_cell(None), "")

    def test_parse_bounded_int_and_positive_int(self):
        self.assertEqual(parse_bounded_int("", default=0, min_value=0, max_value=50, label="Player count"), 0)
        self.assertEqual(parse_bounded_int("10", min_value=0, max_value=50, label="Player count"), 10)
        self.assertEqual(parse_positive_int(" 42 ", label="field"), 42)
        for bad in ("abc", "-1", "51", True):
            with self.assertRaises(ValueError):
                parse_bounded_int(bad, min_value=0, max_value=50, label="Player count")
        for bad_id in ("", "0", "-3", "abc"):
            with self.assertRaises(ValueError):
                parse_positive_int(bad_id, label="field")

    def test_parse_coordinate_and_validate_http_url(self):
        self.assertIsNone(parse_coordinate(" ", min_value=-90, max_value=90, label="Latitude"))
        self.assertEqual(parse_coordinate("23.7805734", min_value=-90, max_value=90, label="Latitude"), Decimal("23.780573"))
        for bad_coord in ("95", "-91", "NaN", "abc"):
            with self.assertRaises(ValueError):
                parse_coordinate(bad_coord, min_value=-90, max_value=90, label="Latitude")
        self.assertEqual(validate_http_url(""), "")
        self.assertEqual(validate_http_url(" https://maps.google.com/?q=1,2 "), "https://maps.google.com/?q=1,2")
        for bad_url in ("javascript:alert(1)", "ftp://example.com", "not-a-url"):
            with self.assertRaises(ValueError):
                validate_http_url(bad_url)


if __name__ == "__main__":
    unittest.main()
