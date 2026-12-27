"""The Service's interface for the page: read, save, peek, state, problems."""
import unittest

from portlandtv import config
from tests.harness import Channel, utc

FILES = ["Show A/Show A - S01E01.mkv", "Show A/Show A - S01E02.mkv",
         "Show B/b.s01e01.mp4"]
DURATIONS = {"Show A - S01E01.mkv": 1200.0, "Show A - S01E02.mkv": 1500.0,
             "b.s01e01.mp4": 1800.0}
CONFIG = {"day_start": "06:00", "day_schedule": [
    {"length": "8h", "repeat": 2, "slots": [{"rule": {"show": "Show A"}}]},
    {"length": "4h", "repeat": 2, "slots": [{"rule": {"show": "Show B"}}]},
]}


class ServiceInterfaceTest(unittest.TestCase):
    def channel(self, config=CONFIG, files=FILES, durations=DURATIONS):
        s = Channel(config, files, durations)
        self.addCleanup(s.close)
        return s

    def test_read_returns_the_saved_yaml(self):
        s = self.channel()
        self.assertEqual(s.service.read()["day_schedule"], CONFIG["day_schedule"])

    def test_save_writes_the_yaml_and_regenerates_an_unstarted_day(self):
        s = self.channel()
        s.tick(utc(2026, 11, 10, 5, 30))  # tomorrow generated, not started
        raw = s.service.read()
        raw["day_schedule"][0]["slots"].append({"rule": {"show": "Show A"}})
        s.service.save(raw)
        self.assertEqual(len(s.service.read()["day_schedule"][0]["slots"]), 2)
        self.assertEqual(len(s.read_json("days/2026-11-10.json")["slots"][0]), 2)

    def test_save_refuses_a_yaml_the_service_cannot_honour(self):
        s = self.channel()
        raw = s.service.read()
        raw["day_schedule"][0]["length"] = "7h"
        with self.assertRaises(config.ConfigError):
            s.service.save(raw)
        self.assertEqual(s.service.read()["day_schedule"][0]["length"], "8h")

    def test_save_with_rebuild_rebuilds_today(self):
        s = self.channel()
        s.tick()
        raw = s.service.read()
        raw["day_schedule"][1]["slots"][0]["rule"] = {"show": "Show A"}
        s.service.save(raw, rebuild=True)
        sources = [i["source"] for i in s.playlist("2026-11-09")["program"]]
        self.assertNotIn(s.path("Show B/b.s01e01.mp4"), sources)

    def test_peek_gives_lengths_and_the_catalogue(self):
        s = self.channel()
        duration, found = s.service.peek(s.service.read()["libraries"])
        self.assertEqual(sorted(found.shows), ["Show A", "Show B"])
        self.assertEqual(duration(s.path("Show B/b.s01e01.mp4")), 1800.0)

    def test_state_is_the_shows_progress_so_far(self):
        s = self.channel()
        self.assertEqual(s.service.state(), {"shows": {}})
        s.tick()
        self.assertIn("Show A", s.service.state()["shows"])

    def test_problems_is_empty_for_a_healthy_channel(self):
        s = self.channel()
        s.tick()
        self.assertEqual(s.service.problems(), [])

    def test_problems_lists_a_generation_error(self):
        s = self.channel()
        with open(s.config_path, "w") as f:
            f.write("day_schedule: [{length: 7h, repeat: 1, slots: []}]\n")
        s.tick()
        self.assertTrue(s.service.problems()[0].startswith(
            "Generation error: Day Schedule totals 7 h"))

    def test_problems_lists_unplayable_files_and_todays_record(self):
        s = self.channel(
            {**CONFIG, "day_schedule": [CONFIG["day_schedule"][0], {
                "length": "4h", "repeat": 2, "slots": [{"rule": {"show": "Show C"}}]}]},
            FILES + ["Show A/Show A - S01E03.mkv"],
            {**DURATIONS, "Show A - S01E03.mkv": None})
        s.tick()
        problems = s.service.problems()
        self.assertIn("Unplayable: " + s.path("Show A/Show A - S01E03.mkv"), problems)
        self.assertIn("2026-11-09: Block 2 Slot 1: show 'Show C' not found", problems)


if __name__ == "__main__":
    unittest.main()
