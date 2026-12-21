"""The Review of a Draft: numbers and problems, from dicts and a duration table."""
import unittest

from portlandtv import distributor, review
from portlandtv.library import Catalogue

A_EPS = ["A/1.mkv", "A/2.mkv", "A/3.mkv"]
SHOWS = {"A": A_EPS, "B": ["B/1.mkv"], "C": ["C/1.mkv", "C/2.mkv"], "D": ["D/1.mkv"]}
MOVIES = ["m1.mkv", "m2.mkv", "m3.mkv"]
DURATIONS = {"A/1.mkv": 1200, "A/2.mkv": 1500, "A/3.mkv": 1300, "B/1.mkv": 1800,
             "C/1.mkv": 600, "C/2.mkv": 600, "D/1.mkv": 1065, "m1.mkv": 5400, "m2.mkv": 7200, "m3.mkv": 6000}
A, B, C = ({"show": s} for s in "ABC")


def draft(day_schedule, show_list=(), show_groups=None):
    return {"libraries": [], "day_schedule": day_schedule, "show_list": list(show_list),
            "show_groups": show_groups or {}}


def run(raw, state=None, warn=25):
    return review.review(raw, Catalogue(SHOWS, MOVIES, [], [], []), DURATIONS.get,
                         state or {"shows": {}}, warn)


class BlockTest(unittest.TestCase):
    def test_airings_start_one_after_another_and_bad_blocks_take_no_time(self):
        rv = run(draft([{"length": "8h", "repeat": 2, "slots": []},
                        {"length": "soon", "repeat": 1, "slots": []},
                        {"length": "4h", "repeat": 2, "slots": []}]))
        self.assertEqual([b.airs for b in rv.blocks], [[0, 28800], [], [57600, 72000]])
        self.assertIsNone(rv.blocks[1].length)
        self.assertEqual(rv.assigned, 24 * 3600)

    def test_each_day_has_its_typical_and_longest_content_and_breaks(self):
        rv = run(draft([{"length": "8h", "repeat": 3, "slots": [
            {"rule": {"movie": "random"}},
            {"weekdays": {"mon": A}}]}]))
        b = rv.blocks[0]
        self.assertEqual([d.typical for d in b.days], [6000 + 1300] + [6000] * 6)
        self.assertEqual([d.longest for d in b.days], [7200 + 1500] + [7200] * 6)
        self.assertEqual([d.breaks for d in b.days], [28800 - 7300] + [28800 - 6000] * 6)
        self.assertEqual(b.slots[1][0], False)
        self.assertEqual(b.slots[1][1][:2], [A, {}])

    def test_empty_slots_and_overruns_are_problems(self):
        rv = run(draft([{"length": "30m", "repeat": 48, "slots": [
            {"rule": A}, {},
            {"weekdays": {d: B for d in ("mon", "tue", "wed", "thu", "fri")}}]}]))
        self.assertEqual(rv.problems[:3], [
            "Block 1 Slot 2 is empty every day: skipped",
            "Block 1 Slot 3 is empty on Sat, Sun: skipped those days",
            "Block 1 content runs past its length on Mon, Tue, Wed, Thu, Fri"])


class FillTest(unittest.TestCase):
    def day(self, length, rule, warn=25):
        return run(draft([{"length": length, "repeat": 1, "slots": [{"rule": rule}]}]),
                   warn=warn).blocks[0].days[0]

    def test_typical_content_longer_than_the_block_overruns(self):
        d = self.day("24m", B)  # 1800 s in 1440
        self.assertEqual((d.overruns, d.may_overrun, d.warn), (True, True, False))

    def test_only_the_longest_content_longer_than_the_block_may_overrun(self):
        d = self.day("24m", A)  # median 1300, longest 1500, in 1440
        self.assertEqual((d.overruns, d.may_overrun), (False, True))

    def test_breaks_over_the_warning_warn_and_exactly_at_it_do_not(self):
        self.assertFalse(self.day("40m", B).warn)  # Breaks 600 of 2400: 25%
        self.assertTrue(self.day("40m", B, warn=20).warn)
        # 435 of 1500 s is exactly 29%, though 29 / 100 * 1500 is 434.99999999999994
        self.assertFalse(self.day("25m", {"show": "D"}, warn=29).warn)

    def test_a_block_whose_length_does_not_parse_has_no_breaks_or_flags(self):
        d = self.day("soon", B)
        self.assertEqual((d.breaks, d.overruns, d.may_overrun, d.warn),
                         (None, False, False, False))

    def test_breaks_over_the_warning_are_a_problem(self):
        rv = run(draft([{"length": "40m", "repeat": 1, "slots": [
            {"weekdays": {"mon": B, "wed": B, "fri": {"show": "C"}}}, {"rule": C}]}]), warn=40)
        # Mon, Wed: B+C fill it; Fri: C+C, Breaks 50%; the rest: C alone, Breaks 75%
        self.assertIn("Block 1 Breaks are over 40% on Tue, Thu, Fri, Sat, Sun", rv.problems)

    def test_breaks_over_the_warning_every_day_say_so(self):
        rv = run(draft([{"length": "40m", "repeat": 1, "slots": [{"rule": B}]}]), warn=20)
        self.assertIn("Block 1 Breaks are over 20% every day", rv.problems)


class ShowListTest(unittest.TestCase):
    def test_entries_without_cells_and_off_list_shows_are_problems(self):
        rv = run(draft([{"length": "24h", "repeat": 1, "slots": [
            {"rule": {"show": "C"}},  # fixed: never off-list
            {"weekdays": {"mon": A, "tue": {"show": "C"}, "wed": {"movie": "random"}}}]}],
            [A, B, {"group": "G"}, {"show": "Gone"}], {"G": ["B"]}))
        self.assertEqual(rv.problems[-4:], [
            "Show List: B has no cells on the grid",
            "Show List: Show Group: G has no cells on the grid",
            "Show List: show:Gone has no cells on the grid",
            "C is on the grid but not in the Show List"])

    def test_entries_count_episodes_left_cells_and_members(self):
        state = {"shows": {"A": {"path": "A/1.mkv", "key": [1, 1]}}}
        rv = run(draft([{"length": "24h", "repeat": 1, "slots": [
            {"rule": A}, {"weekdays": {"mon": {"group": "G"}, "tue": {"group": "G"}}}]}],
            [A, {"group": "G"}], {"G": ["B", "C"]}), state)
        a, g = rv.entries
        self.assertEqual((a.key, a.left, a.cells, a.members), ("show:A", 2, 7, [("A", 2)]))
        self.assertEqual((g.key, g.left, g.cells, g.members),
                         ("group:G", 3, 2, [("B", 1), ("C", 2)]))
        self.assertEqual((a.weeks, g.weeks), (2 / 7, 1.5))

    def test_an_entry_with_no_cells_has_no_weeks_left(self):
        rv = run(draft([{"length": "24h", "repeat": 1, "slots": []}], [A]))
        self.assertIsNone(rv.entries[0].weeks)


class PreviewTest(unittest.TestCase):
    RAW = draft([{"length": "24h", "repeat": 1, "slots": [
        {"rule": C}, {"weekdays": {"mon": A, "tue": A, "wed": B}}, {"weekdays": {}}]}],
        [A, B])

    def test_rows_changed_cells_and_weeks_left_after(self):
        pv = review.preview(self.RAW, run(self.RAW))
        self.assertEqual([(n, m) for n, m, _, _ in pv.rows], [(1, 2), (1, 3)])
        self.assertEqual(pv.rows[0][2][:4], ["show:A", "show:A", "show:B", ""])
        # in turn, day by day: Mon Slot 2, Mon Slot 3, Tue Slot 2, ...
        self.assertEqual(pv.rows[0][3], ["show:A"] * 7)
        self.assertEqual(pv.rows[1][3], ["show:B"] * 7)
        self.assertEqual(pv.changed, 5 + 7)  # Wed..Sun, and all of Slot 3
        self.assertEqual(pv.weeks, [3 / 7, 1 / 7])

    def test_refused_with_no_entries(self):
        raw = draft(self.RAW["day_schedule"])
        with self.assertRaises(distributor.Refused):
            review.preview(raw, run(raw))


if __name__ == "__main__":
    unittest.main()
