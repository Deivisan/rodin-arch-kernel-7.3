import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab/swarm/w12-73-irq12"))
from irq12_core import base_plan, NUMERIC_FIELDS
from irq12_gate import validate, approved

def mut(**kw):
    p = base_plan(); p.update(kw); return p

class TestIrq12(unittest.TestCase):
    def test_base_ok(self): self.assertTrue(approved(base_plan()))
    def test_design_ok(self):
        self.assertTrue(approved(mut(affinity_policy="design-only-per-cluster",
            wake_policy="design-only-wakeirq", wake_rationale="desenho", trigger="level")))
    def test_neg_status(self): self.assertFalse(approved(mut(status="FLASHABLE")))
    def test_neg_hw(self): self.assertFalse(approved(mut(hw=1)))
    def test_neg_hw_bool(self): self.assertFalse(approved(mut(hw=False)))
    def test_neg_authorizes(self): self.assertFalse(approved(mut(authorizes=True)))
    def test_neg_flashable(self): self.assertFalse(approved(mut(flashable=True)))
    def test_neg_its(self): self.assertFalse(approved(mut(its=True)))
    def test_neg_lpi(self): self.assertFalse(approved(mut(lpi=True)))
    def test_neg_msi(self): self.assertFalse(approved(mut(msi=True)))
    def test_neg_spi_num(self): self.assertFalse(approved(mut(spi=42)))
    def test_neg_cpu_num(self): self.assertFalse(approved(mut(cpu=0)))
    def test_neg_mask(self): self.assertFalse(approved(mut(affinity_mask=0xF)))
    def test_neg_priority(self): self.assertFalse(approved(mut(priority=0xA0)))
    def test_neg_base(self): self.assertFalse(approved(mut(gic_dist_base=0x1000)))
    def test_neg_wake_irq(self): self.assertFalse(approved(mut(wake_irq=7)))
    def test_neg_wake_enabled(self): self.assertFalse(approved(mut(wake_enabled=True)))
    def test_neg_affinity_policy(self): self.assertFalse(approved(mut(affinity_policy="pin-cpu0")))
    def test_neg_wake_policy(self): self.assertFalse(approved(mut(wake_policy="always-on")))
    def test_neg_trigger(self): self.assertFalse(approved(mut(trigger="both-edges-numeric")))
    def test_neg_managed_sem_rationale(self):
        self.assertFalse(approved(mut(affinity_policy="design-only-managed")))
    def test_neg_wake_sem_rationale(self):
        self.assertFalse(approved(mut(wake_policy="design-only-eint-parent")))
    def test_neg_missing_numeric(self):
        p = base_plan(); del p["intid"]; self.assertFalse(approved(p))
    def test_neg_unknown_key(self): self.assertFalse(approved(mut(flash=True)))
    def test_neg_non_dict(self): self.assertEqual(validate(None), ["plano nao-dict"])
    def test_all_numeric_null(self):
        p = base_plan()
        self.assertTrue(all(p[k] is None for k in NUMERIC_FIELDS))

if __name__ == "__main__":
    unittest.main()
