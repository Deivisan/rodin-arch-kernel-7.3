"""Offline proof orch3-03: Goodix GT9916R storm guard fix (patch 0126
on top of 0124). NAO-FLASHABLE, HW=0, DT stays disabled, raw off.

Constants parsed from the real patches. Two models:
 1. accounting simulation (new quiet-decay vs old valid-reset),
 2. exhaustive interleaving of rearm x suspend x resume with lock
    and cancel_delayed_work_sync semantics (old vs new locking).
"""
import itertools
import pathlib
import re
import unittest

HERE = pathlib.Path(__file__).resolve().parent
BASE = HERE.parent
P123 = (BASE / "patches/rodin/0123-input-touchscreen-goodix-berlin-spi-add-GT9916R-comp.patch").read_text()
P124 = (BASE / "patches/rodin/0124-input-touchscreen-goodix-berlin-add-IRQ-storm-guard.patch").read_text()
P126 = (BASE/"patches/rodin/0125-input-touchscreen-goodix-berlin-storm-guard-oscillation-rearm-race.patch").read_text()
DTSI = (BASE / "arch/arm64/boot/dts/mediatek/mt6899-touch-goodix.dtsi").read_text()


def const(name, text):
    m = re.search(rf"GOODIX_BERLIN_STORM_{name}\s+(\d+)", text)
    assert m, name
    return int(m.group(1))


INV = const("INVALID_MAX", P124)
WIN = const("WINDOW_MS", P124)
WMAX = const("WINDOW_MAX", P124)
EP = const("EPISODES_MAX", P124)
BMIN = const("BACKOFF_MIN_MS", P124)
BMAX = const("BACKOFF_MAX_MS", P124)
QUIET = const("QUIET_MS", P126)


class Guard:
    """Mirror of 0124+0126 accounting. old=True mirrors 0124 only."""

    def __init__(self, old=False):
        self.old = old
        self.cons = self.winv = self.ep = 0
        self.ws = self.last_trip = 0
        self.dis = self.lat = False
        self.bo = []          # scheduled backoffs (latch schedules none)

    def _decay(self, t):
        if not self.old and self.ep and t > self.last_trip + QUIET:
            self.ep = 0

    def valid(self, t):
        self.cons = 0
        if self.old:
            self.ep = 0       # 0124 bug: 1 valid erases all episodes
        else:
            self._decay(t)    # 0126: only quiet period decays

    def rearm(self):
        if self.lat or not self.dis:
            return False
        self.dis = False
        self.cons = self.winv = 0
        return True

    def invalid(self, t):
        if self.lat or self.dis:
            return True
        self._decay(t)
        if t > self.ws + WIN:
            self.ws, self.winv = t, 0
        self.cons += 1
        self.winv += 1
        if self.cons >= INV or self.winv >= WMAX:
            self.ep += 1
            self.dis = True
            self.lat = self.ep >= EP
            self.cons = self.winv = 0
            self.ws = self.last_trip = t
            if not self.lat:
                self.bo.append(min(BMAX, BMIN << min(self.ep - 1, 5)))
            return True
        return False

    def burst_trip(self, t):
        """INV invalids at 135/s starting t; return trip time."""
        for i in range(1000):
            tt = t + i * 1000 // 135
            if self.invalid(tt):
                return tt
        raise AssertionError("no trip")


class AccountingTest(unittest.TestCase):
    def test_constants(self):
        self.assertEqual((INV, WIN, WMAX, EP, BMIN, BMAX),
                         (16, 1000, 64, 5, 100, 3200))
        self.assertGreater(QUIET, 3 * BMAX)  # decay >> max backoff

    def test_oscillation_now_latches(self):
        # trip -> rearm -> ONE valid -> trip ... (the 0124 hole)
        g, t = Guard(), 0
        for ep in range(EP):
            t = g.burst_trip(t)
            self.assertEqual(g.ep, ep + 1)
            if ep < EP - 1:
                t += g.bo[-1] + 1
                self.assertTrue(g.rearm())
                g.valid(t)            # single valid header
                t += 1
        self.assertTrue(g.lat)
        self.assertFalse(g.rearm())
        self.assertEqual(g.bo, [100, 200, 400, 800])

    def test_oscillation_old_never_latches(self):
        g, t = Guard(old=True), 0
        for _ in range(20):
            t = g.burst_trip(t) + g.bo[-1] + 1
            self.assertTrue(g.rearm())
            g.valid(t)
            t += 1
        self.assertFalse(g.lat)       # regression contrast

    def test_fast_valid_streak_still_accumulates(self):
        # 1000 valids inside the quiet period != recovery proof:
        # recurrence < QUIET after a trip still counts.
        g = Guard()
        t = g.burst_trip(0)
        self.assertTrue(g.rearm())
        for i in range(1000):
            g.valid(t + 1 + i)
        g.burst_trip(t + 2000)
        self.assertEqual(g.ep, 2)

    def test_recovery_after_quiet_valid(self):
        g = Guard()
        t = g.burst_trip(0)
        t = g.burst_trip(t + g.bo[-1] + 1) if g.rearm() else t
        self.assertEqual(g.ep, 2)
        self.assertTrue(g.rearm())
        g.valid(g.last_trip + QUIET)        # boundary: not yet
        self.assertEqual(g.ep, 2)
        g.valid(g.last_trip + QUIET + 1)    # time_after: decayed
        self.assertEqual(g.ep, 0)
        g.burst_trip(g.last_trip + QUIET + 2)
        self.assertEqual(g.ep, 1)
        self.assertFalse(g.lat)

    def test_idle_recovery_decays_on_invalid_path(self):
        g = Guard()
        g.burst_trip(0)
        self.assertTrue(g.rearm())
        # no valid events at all; next burst long after quiet
        g.burst_trip(QUIET + 5000)
        self.assertEqual(g.ep, 1)

    def test_sparse_recurrence_never_latches(self):
        g, t = Guard(), 0
        for _ in range(10):           # one trip per QUIET+5s, valids between
            t = g.burst_trip(t)
            self.assertEqual(g.ep, 1)
            self.assertTrue(g.rearm())
            t += QUIET + 5000
            g.valid(t)
            t += 1
        self.assertFalse(g.lat)

    def test_measured_storm_and_normal_use(self):
        g, t = Guard(), 0             # 135 invalid/s, no valid: latch
        for ep in range(EP):
            t = g.burst_trip(t)
            if ep < EP - 1:
                t += g.bo[-1] + 1
                self.assertTrue(g.rearm())
        self.assertTrue(g.lat)
        g = Guard()                   # 120 Hz valid + sparse spurious
        for i in range(1200):
            if i % 97 == 0:
                self.assertFalse(g.invalid(i * 1000 // 120))
            g.valid(i * 1000 // 120)
        self.assertEqual(g.ep, 0)
        g = Guard()                   # dense valid+invalid: window trips
        for burst in range(20):
            for _ in range(INV - 1):
                g.invalid(burst * 10)
            if g.dis:
                break
            g.valid(burst * 10)
        self.assertTrue(g.dis)


# --- rearm x suspend x resume interleavings -------------------------
# Actors step atomically; acquire blocks while lock held;
# cancel_delayed_work_sync blocks while rearm running, cancels it
# if not started. Resume starts only after suspend completes.
# Scenario A: rearm pending (guard owns IRQ, depth=1) races suspend,
#   then resume.  Scenario B: rearm work scheduled after suspend's
#   cancel point (handler tripped mid-suspend) is still pending at
#   resume and races it -- the 0124 double-enable window: resume
#   published suspended=false and dropped the lock before reading
#   storm_irq_disabled, so the work could claim+enable and resume
#   then enabled again.  0126 holds the lock across publish+decide
#   +enable in resume and across claim+reset+enable in rearm, so
#   the work either aborts on suspended or sees guard cleared.

def run_interleavings(new, scenario):
    # state: depth, susp, guard, powered, lock, ra, su, su_dis, re, sched2, viol
    # ra: 0 lock,1 check,2 reset,3 enable,4 done-unlock,5 done,9 cancelled
    # su: 0 lock,1 publish,2 unlock,3 disable,4 cancel,5 power_off,6 done
    # re: -1 wait,0 power_on,1 lock,2 publish,3 decide,4 done
    if scenario == "A":
        init = (1, False, True, True, None, 0, 0, False, -1, False, ())
    else:
        init = (1, True, True, False, None, 0, 6, False, -1, False, ())
    done, bad, stack, seen = 0, [], [(init, ())], set()
    while stack:
        st, trace = stack.pop()
        if st in seen:
            continue
        seen.add(st)
        depth, susp, guard, powered, lock, ra, su, su_dis, re_, sched2, viol = st
        if viol:
            bad.append((trace, viol)); continue
        steps = []
        def push(ns, label): steps.append((ns, trace + (label,)))
        if ra == 0 and lock is None:
            push((depth, susp, guard, powered, "ra", 1, su, su_dis, re_, sched2, viol), "ra.lock")
        elif ra == 1:
            if guard and not susp:
                push((depth, susp, False, powered, lock, 2, su, su_dis, re_, sched2, viol), "ra.claim")
            else:
                push((depth, susp, guard, powered, None, 5, su, su_dis, re_, sched2, viol), "ra.abort")
        elif ra == 2:  # reset; old dropped lock before it
            push((depth, susp, guard, powered, "ra" if new else None, 3, su, su_dis, re_, sched2, viol), "ra.reset")
        elif ra == 3:
            v = viol + (("unbalanced-enable",) if depth == 0 else ()) \
                     + (("enable-powered-off",) if not powered else ())
            push((max(depth-1, 0), susp, guard, powered, lock, 4, su, su_dis, re_, sched2, v), "ra.enable")
        elif ra == 4:
            push((depth, susp, guard, powered, None, 5, su, su_dis, re_, sched2, viol), "ra.done")
        if su == 0 and lock is None:
            push((depth, susp, guard, powered, "su", ra, 1, su_dis, re_, sched2, viol), "su.lock")
        elif su == 1:
            push((depth, True, guard, powered, lock, ra, 2, not guard, re_, sched2, viol), "su.publish")
        elif su == 2:
            push((depth, susp, guard, powered, None, ra, 3, su_dis, re_, sched2, viol), "su.unlock")
        elif su == 3:
            push((depth + (1 if su_dis else 0), susp, guard, powered, lock, ra, 4, su_dis, re_, sched2, viol), "su.disable")
        elif su == 4:
            if ra == 0:
                push((depth, susp, guard, powered, lock, 9, 5, su_dis, re_, sched2, viol), "su.cancel-pending")
            elif ra in (5, 9):
                push((depth, susp, guard, powered, lock, ra, 5, su_dis, re_, sched2, viol), "su.cancel-done")
        elif su == 5:
            v = viol + (("power-off-irq-unmasked",) if depth == 0 else ())
            push((depth, susp, guard, False, lock, ra, 6, su_dis, re_, sched2, v), "su.power_off")
        if su == 6 and re_ == -1:
            push((depth, susp, guard, True, lock, ra, su, su_dis, 0, sched2, viol), "re.power_on")
        elif re_ == 0 and lock is None:
            push((depth, susp, guard, powered, "re", ra, su, su_dis, 1, sched2, viol), "re.lock")
        elif re_ == 1:  # publish; new keeps lock through decide+enable
            push((depth, False, guard, powered, "re" if new else None, ra, su, su_dis, 2, sched2, viol), "re.publish")
        elif re_ == 2:
            if guard:
                push((depth, susp, guard, powered, None, ra, su, su_dis, 3, True, viol), "re.schedule")
            else:
                v = viol + (("unbalanced-enable",) if depth == 0 else ())
                push((max(depth-1, 0), susp, guard, powered, None, ra, su, su_dis, 3, sched2, v), "re.enable")
        elif re_ == 3:
            push((depth, susp, guard, powered, lock, ra, su, su_dis, 4, sched2, viol), "re.done")
        if not steps:
            v = viol
            if sched2:
                # either rearm2 still pending (depth1, guard owns) or
                # the pending instance already consumed it (depth0)
                if not ((depth == 1 and guard) or (depth == 0 and not guard)):
                    v += (f"scheduled-state depth={depth} guard={guard}",)
                if susp or not powered:
                    v += ("scheduled-while-suspended",)
            elif depth != 0:
                v += (f"final-depth-{depth}",)
            done += 1
            if v:
                bad.append((trace, v))
            continue
        stack.extend(steps)
    return done, bad


class RaceTest(unittest.TestCase):
    def test_new_locking_no_violation(self):
        for sc in "AB":
            done, bad = run_interleavings(new=True, scenario=sc)
            self.assertGreater(done, 0, sc)
            self.assertEqual(bad, [], sc)

    def test_old_locking_has_violation(self):
        # sanity: model catches the 0124 race (scenario B double-enable)
        done_b, bad_b = run_interleavings(new=False, scenario="B")
        self.assertGreater(done_b, 0)
        self.assertTrue(bad_b, "old model should exhibit the race")
        print("old-B violating traces:", len(bad_b), bad_b[0])


class StaticTest(unittest.TestCase):
    def test_patch_shape(self):
        self.assertIn("storm_decay_locked", P126)
        self.assertIn("STORM_QUIET_MS", P126)
        # valid no longer zeroes episodes (only decay helper may)
        valid_seg = P126.split("goodix_berlin_storm_valid")[1].split("storm_rearm")[0]
        self.assertNotIn("+\tcd->storm_episodes = 0;", valid_seg)
        # rearm: enable before unlock, no unlock before reset
        self.assertIn(" \tenable_irq(cd->irq);\n+\tmutex_unlock(&cd->storm_lock);", P126)
        self.assertIn("-\tmutex_unlock(&cd->storm_lock);\n \n \t/* Clear", P126)
        # resume reads latched under lock (lock added before the if)
        re_seg = P126.split("goodix_berlin_resume")[-1]
        self.assertLess(re_seg.index("+\tmutex_lock"), re_seg.index("storm_latched)"))
        # backoff only on trip: added inside trip block, old removed
        self.assertIn("+\t\tbackoff_ms", P126)
        self.assertIn("-\tbackoff_ms", P126)

    def test_raw_off_disabled(self):
        for txt in (P123, P124, P126):
            self.assertNotRegex(txt, r"raw_enabled\s*=\s*true|raw.*=\s*true")
        self.assertIn("never enabled", P126)
        self.assertGreaterEqual(DTSI.count('status = "disabled"'), 2)
        self.assertNotIn('status = "okay"', DTSI)
        self.assertIn("NAO-FLASHABLE", P126)


if __name__ == "__main__":
    unittest.main(verbosity=2)
