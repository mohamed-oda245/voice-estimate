#!/usr/bin/env python3
"""Tests for the voice-note-to-estimate parser."""
import unittest
from datetime import datetime, timedelta, timezone
from parser import parse, approve_line, due_actions, mark_nudged, ADVISOR_LIMIT

T0 = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)

TRANSCRIPT = (
    "Front brake pads are worn, metal on metal, that's bad. "
    "Rear tyre has a nail in it. "
    "Oil change is due soon. "
    "Air filter is fine. "
    "Battery checks out."
)


class Parsing(unittest.TestCase):
    def setUp(self):
        self.est = parse(TRANSCRIPT, now=T0)

    def test_one_line_per_problem(self):
        parts = [i.part for i in self.est.items]
        self.assertEqual(parts, ["front brake pads", "rear tyre", "oil change", "air filter", "battery"])

    def test_severity_from_the_technicians_words(self):
        sev = {i.part: i.severity for i in self.est.items}
        self.assertEqual(sev["front brake pads"], "red")
        self.assertEqual(sev["oil change"], "yellow")
        self.assertEqual(sev["air filter"], "green")

    def test_prices_come_from_the_book_not_from_the_transcript(self):
        prices = {i.part: i.price for i in self.est.items}
        self.assertEqual(prices["front brake pads"], 1200)
        self.assertEqual(prices["rear tyre"], 850)

    def test_green_items_are_not_billable(self):
        for i in self.est.items:
            if i.severity == "green":
                self.assertFalse(i.billable)

    def test_nothing_is_approved_before_the_customer_says_so(self):
        self.assertEqual(self.est.total, 0)
        self.assertTrue(all(i.status == "pending" for i in self.est.items))


class Approval(unittest.TestCase):
    def test_approving_lines_adds_to_the_total(self):
        e = parse(TRANSCRIPT, now=T0)
        approve_line(e, "front brake pads")
        approve_line(e, "oil change")
        self.assertEqual(e.total, 2050)

    def test_declining_sets_a_callback_and_does_not_charge(self):
        e = parse(TRANSCRIPT, now=T0)
        approve_line(e, "rear tyre", approve=False)
        self.assertEqual(e.total, 0)
        self.assertEqual(e.callback_due, T0 + timedelta(days=30))

    def test_advisor_approval_required_above_the_limit(self):
        e = parse(TRANSCRIPT, now=T0)
        approve_line(e, "front brake pads")   # 1200
        approve_line(e, "rear tyre")          # 850 -> 2050 total
        self.assertGreater(e.total, ADVISOR_LIMIT)
        self.assertTrue(e.needs_advisor)


class FollowUp(unittest.TestCase):
    def test_waits_before_nudging(self):
        e = parse(TRANSCRIPT, now=T0)
        self.assertIn("waiting", due_actions(e, T0 + timedelta(minutes=10)))

    def test_nudges_after_45_minutes(self):
        e = parse(TRANSCRIPT, now=T0)
        self.assertIn("nudge_customer", due_actions(e, T0 + timedelta(minutes=46)))

    def test_no_nudge_once_nudged(self):
        e = parse(TRANSCRIPT, now=T0)
        mark_nudged(e, T0 + timedelta(minutes=46))
        self.assertNotIn("nudge_customer", due_actions(e, T0 + timedelta(minutes=90)))

    def test_no_nudge_when_nothing_is_pending(self):
        e = parse(TRANSCRIPT, now=T0)
        for i in e.items:
            if i.billable:
                approve_line(e, i.part, approve=False)
        self.assertNotIn("nudge_customer", due_actions(e, T0 + timedelta(minutes=90)))

    def test_callback_fires_after_thirty_days(self):
        e = parse(TRANSCRIPT, now=T0)
        approve_line(e, "rear tyre", approve=False)
        self.assertNotIn("callback_declined_item", due_actions(e, T0 + timedelta(days=29)))
        self.assertIn("callback_declined_item", due_actions(e, T0 + timedelta(days=31)))


class Robustness(unittest.TestCase):
    def test_empty_transcript_yields_nothing(self):
        self.assertEqual(parse("", now=T0).items, [])

    def test_small_talk_is_ignored(self):
        e = parse("So yeah, the car came in this morning and I had a look around.", now=T0)
        self.assertEqual(e.items, [])

    def test_unknown_part_is_ignored_rather_than_priced_at_zero(self):
        e = parse("The flux capacitor is worn out.", now=T0)
        self.assertEqual(e.items, [])

    def test_repeated_part_mentioned_twice_appears_once(self):
        e = parse("Front brake pads worn. Front brake pads are really worn.", now=T0)
        self.assertEqual(len([i for i in e.items if i.part == "front brake pads"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
