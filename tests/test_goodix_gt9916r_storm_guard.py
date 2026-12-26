"""Offline proof for patches/rodin/0124 (Goodix Berlin IRQ storm guard).

Parses the guard constants out of the real patch (no duplicated
magic numbers) and simulates the exact accounting: consecutive
invalid budget, 1s window budget, exponential backoff, latch after
N episodes, and reset on a valid event.  Negative cases included:
a normal 120 Hz valid stream and sparse spurious IRQs must never
trip; the measured rodin storm (135 invalid/s, header all zero)
must trip fast and latch.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/rodin/0124-input-touchscreen-goodix-berlin-add-IRQ-storm-guard.patch"
COMPAT = ROOT / "patches/rodin/0123-input-touchscreen-goodix-berlin-spi-add-GT9916R-comp.patch"


def consts():
    text = PATCH.read_text()
    out = {}
    for name in ("INVALID_MAX", "WINDOW_MS", "WINDOW_MAX",
                 "EPISODES_MAX", "BACKOFF_MIN_MS", "BACKOFF_MAX_MS"):
        m = re.search(rf"GOODIX_BERLIN_STORM_{name}\s+(\d+)", text)
        assert m, name
        out[name] = int(m.group(1))
    return out


class Guard:
    """Mirror of goodix_berlin_storm_invalid/valid accounting."""

    def __init__(self, c):
        self.c = c
        self.consecutive = 0
        self.window_start = 0
        self.window_invalid = 0
        self.episodes = 0
        self.disabled = False
        self.latched = False
        self.backoffs = []

    def valid(self):
        # Driver: valid resets consecutive/episodes, not the window.
        self.consecutive = 0
        self.episodes = 0

    def rearm(self):
        if self.latched or not self.disabled:
            return False
        self.disabled = False
        self.consecutive = 0
        self.window_invalid = 0
        return True

    def invalid(self, now_ms):
        if self.latched or self.disabled:
            return True
        if now_ms > self.window_start + self.c["WINDOW_MS"]:
            self.window_start = now_ms
            self.window_invalid = 0
        self.consecutive += 1
        self.window_invalid += 1
        if (self.consecutive >= self.c["INVALID_MAX"]
                or self.window_invalid >= self.c["WINDOW_MAX"]):
            self.episodes += 1
            self.disabled = True
            self.latched = self.episodes >= self.c["EPISODES_MAX"]
            self.consecutive = 0
            self.window_invalid = 0
            self.window_start = now_ms
            self.backoffs.append(min(
                self.c["BACKOFF_MAX_MS"],
                self.c["BACKOFF_MIN_MS"] << min(self.episodes - 1, 5)))
            return True
        return False


class StormGuardTest(unittest.TestCase):
    def setUp(self):
        self.c = consts()
        self.g = Guard(self.c)

    def test_constants_sane(self):
        self.assertGreaterEqual(self.c["INVALID_MAX"], 2)
        self.assertLessEqual(self.c["INVALID_MAX"], 64)
        self.assertGreater(self.c["WINDOW_MAX"], self.c["INVALID_MAX"])
        self.assertGreaterEqual(self.c["EPISODES_MAX"], 2)
        self.assertLess(self.c["BACKOFF_MIN_MS"], self.c["BACKOFF_MAX_MS"])

    def test_measured_storm_trips_fast_and_latches(self):
        # 135 invalid/s, rearm after each backoff, never a valid event.
        now = 0
        for episode in range(self.c["EPISODES_MAX"]):
            tripped_at = None
            for i in range(135):
                if self.g.invalid(now + i * 1000 // 135):
                    tripped_at = i + 1
                    break
            self.assertIsNotNone(tripped_at, f"episode {episode}")
            self.assertLessEqual(tripped_at, self.c["INVALID_MAX"])
            now += 1000 + self.g.backoffs[-1]
            if episode < self.c["EPISODES_MAX"] - 1:
                self.assertFalse(self.g.latched)
                self.assertTrue(self.g.rearm())
        self.assertTrue(self.g.latched)
        self.assertFalse(self.g.rearm(), "latched IRQ must stay off")
        self.assertEqual(self.g.backoffs,
                         sorted(self.g.backoffs), "backoff must grow")

    def test_valid_stream_never_trips(self):
        for i in range(120 * 10):  # 120 Hz touch for 10 s
            self.assertFalse(self.g.invalid(i * 1000 // 120) if i % 97 == 0
                             else False)
            self.g.valid()
        self.assertEqual(self.g.episodes, 0)

    def test_sparse_spurious_never_trips(self):
        for sec in range(60):  # 1 spurious IRQ/s, valid in between
            self.assertFalse(self.g.invalid(sec * 1000))
            self.g.valid()
        self.assertFalse(self.g.disabled)

    def test_window_budget_without_consecutive_run(self):
        # Invalid bursts separated by valid events still trip on the
        # window budget if they are dense enough.
        tripped = False
        for burst in range(100):
            for _ in range(self.c["INVALID_MAX"] - 1):
                if self.g.invalid(burst * 10):
                    tripped = True
            self.g.valid()
            if tripped:
                break
        self.assertTrue(tripped, "window budget must trip")

    def test_patch_fail_closed_shape(self):
        text = PATCH.read_text()
        for needle in ("disable_irq_nosync", "storm_latched",
                       "goodix_berlin_is_dummy_data",
                       "cancel_delayed_work_sync"):
            self.assertIn(needle, text)
        # Raw-data mode must never be enabled by this driver.
        self.assertNotIn("raw_enabled, true", text)
        self.assertNotIn("0x90", text.split("storm guard")[1][:2000]
                         if "storm guard" in text else text)

    def test_compat_patch_shape(self):
        text = COMPAT.read_text()
        self.assertIn('goodix,gt9916r', text)
        self.assertIn("gt9916_data", text)
        # Second-source vendor compatible must not be claimed.
        self.assertNotIn('{ .compatible = "xiaomi,touch-spi"', text)


if __name__ == "__main__":
    unittest.main()
