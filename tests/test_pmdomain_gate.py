#!/usr/bin/env python3
import copy, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
CHECKER = ROOT / "scripts" / "check_mt6899_pmdomain.py"
from check_mt6899_pmdomain import check, proof_ok

GOOD = {"bus_prot_steps": 62, "vcp_ready_proven": True, "clocks_proven": True,
        "hw_validated": True, "deivison_ok": True, "source": "vendor+HW",
        "sha256": "a" * 64}

class Gate(unittest.TestCase):
    def mutated(self, rel, old, new):
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d)
        for _rel in ("drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                    "include/dt-bindings/power/mediatek,mt6899-power.h",
                    "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi",
                    "patches/rodin/0127-pmdomain-mediatek-add-MT6899-power-domain-data-heade.patch",
                    "patches/rodin/0128-pmdomain-mediatek-add-MT6899-SCPSYS-HFRPSYS-data.patch"):
            (d/_rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT/_rel, d/_rel)
        p = d / rel; t = p.read_text(); self.assertIn(old, t)
        p.write_text(t.replace(old, new, 1)); return d

    def test_staging_ok(self):
        r = check(ROOT)
        self.assertTrue(r["ok"], r); self.assertFalse(r["authorizes_flip"])
        self.assertEqual((r["spm"], r["hfrp_direct"], r["hwv"]), (7, 17, 7))
        self.assertEqual(r["hfrp_holes"], [0, 1, 5, 6, 7, 8, 9, 18])

    def test_host_compile_and_run(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "host_test"
            cmd = ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                   "-I", str(ROOT/"tests/pmdomain-stub-include"),
                   "-I", str(ROOT/"drivers/pmdomain/mediatek"),
                   str(ROOT/"tests/host_test_pmdomain.c"), "-o", str(exe)]
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            out = subprocess.run([str(exe)], check=True, capture_output=True, text=True)
            self.assertIn("PASS", out.stdout)

    def test_flip_dtsi_rejected(self):
        d = self.mutated("arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi",
                         'status = "disabled"', 'status = "okay"')
        self.assertFalse(check(d)["ok"])

    def test_flip_enable_rejected(self):
        d = self.mutated("drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                         "MT6899_SCPSYS_ENABLE_ALLOWED\t0",
                         "MT6899_SCPSYS_ENABLE_ALLOWED\t1")
        self.assertFalse(check(d)["ok"])

    def test_ctl_shift_rejected(self):
        d = self.mutated("drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                         'MT6899_HFRP_DOMAIN("dp-tx", 0xEB0)',
                         'MT6899_HFRP_DOMAIN("dp-tx", 0xEB8)')
        self.assertFalse(check(d)["ok"])

    def test_hwv_shift2_claim_rejected(self):
        d = self.mutated("drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                         'MT6899_HWV_DOMAIN("vde0", 3)',
                         'MT6899_HWV_DOMAIN("vde0", 2)')
        self.assertFalse(check(d)["ok"])

    def test_hole_child_rejected(self):
        d = self.mutated("arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi",
                         "power-domain@2 {", "power-domain@1 {")
        self.assertFalse(check(d)["ok"])  # reg still 2 -> child set mismatch/hole path

    def test_patch_header_removed_rejected(self):
        d = self.mutated("patches/rodin/0127-pmdomain-mediatek-add-MT6899-power-domain-data-heade.patch",
                         "create mode 100644 drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                         "create mode 100644 drivers/pmdomain/mediatek/other.h")
        self.assertFalse(check(d)["ok"])

    def test_proof_manifest_strict(self):
        self.assertTrue(proof_ok(GOOD))
        for k, v in [("hw_validated", "true"), ("hw_validated", 1),
                     ("bus_prot_steps", 61), ("deivison_ok", False),
                     ("sha256", "xyz")]:
            m = copy.deepcopy(GOOD); m[k] = v
            self.assertFalse(proof_ok(m), (k, v))
        m = copy.deepcopy(GOOD); m["extra"] = 1; self.assertFalse(proof_ok(m))

if __name__ == "__main__":
    unittest.main()
