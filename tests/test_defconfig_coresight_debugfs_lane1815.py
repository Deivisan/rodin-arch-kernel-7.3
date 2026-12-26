#!/usr/bin/env python3
"""Lane1815: DEBUG_FS/CORESIGHT/KALLSYMS_ALL fail-closed (NAO-FLASHABLE).
Na main 0a52ed0 os 13 simbolos estavam =y/=m, o checker dava PASS
(familias nao cobertas) e o mini-build nem chamava o checker.
"""
import pathlib, subprocess, sys, tempfile, unittest
HERE = pathlib.Path(__file__).resolve().parents[1]
CHECKER = HERE / "scripts/check_defconfig_perigoso.py"
DEFCONFIG = HERE / "arch/arm64/configs/rodin_defconfig"
SEED_OFF = HERE / "arch/arm64/configs/seed-off.config"
OFF = ["DEBUG_FS","PTDUMP_STAGE2_DEBUGFS","KALLSYMS_ALL","CORESIGHT",
 "CORESIGHT_LINK_AND_SINK_TMC","CORESIGHT_CATU","CORESIGHT_SINK_TPIU",
 "CORESIGHT_SINK_ETBV10","CORESIGHT_STM","CORESIGHT_CPU_DEBUG",
 "CORESIGHT_CTI","ARM_CORESIGHT_PMU_ARCH_SYSTEM_PMU",
 "NVIDIA_CORESIGHT_PMU_ARCH_SYSTEM_PMU"]
def run(*args):
    r = subprocess.run([sys.executable, str(CHECKER), *args],
                       capture_output=True, text=True, timeout=30)
    return r.returncode, r.stdout + r.stderr
class Lane1815(unittest.TestCase):
    def test_seed_real_passa(self):
        for f in (DEFCONFIG, SEED_OFF):
            rc, out = run("--seed", str(f)); self.assertEqual(rc, 0, out)
    def test_cada_simbolo_ligado_falha(self):
        base = DEFCONFIG.read_text()
        for sym in OFF:
            for val in ("y", "m"):
                mut = base.replace(f"# CONFIG_{sym} is not set",
                                   f"CONFIG_{sym}={val}", 1)
                self.assertNotEqual(mut, base, sym)
                with tempfile.TemporaryDirectory() as td:
                    p = pathlib.Path(td) / "rodin_defconfig"; p.write_text(mut)
                    rc, out = run("--seed", str(p))
                    self.assertEqual(rc, 1, f"{sym}={val}: {out}")
                    self.assertIn(sym, out)
    def test_pin_removido_falha_seed_regen_ok(self):
        base = DEFCONFIG.read_text().replace("# CONFIG_DEBUG_FS is not set\n", "", 1)
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "cfg"; p.write_text(base)
            self.assertEqual(run("--seed", str(p))[0], 1)
            self.assertEqual(run("--regen", str(p))[0], 0)
    def test_fragmento_ligando_falha(self):
        with tempfile.TemporaryDirectory() as td:
            (pathlib.Path(td) / "rodin-73-x.config").write_text("CONFIG_CORESIGHT_STM=m\n")
            rc, out = run("--seed", str(DEFCONFIG), "--fragments", td)
            self.assertEqual(rc, 1, out)
    def test_kallsyms_base_sem_falso_positivo(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "cfg"
            p.write_text(DEFCONFIG.read_text() + "CONFIG_KALLSYMS=y\n")
            self.assertEqual(run("--seed", str(p))[0], 0)
    def test_mini_build_chama_checker(self):
        t = (HERE / "scripts/ci/mini-build.sh").read_text()
        self.assertIn('check_defconfig_perigoso.py" --seed "$DEFCONFIG"', t)
if __name__ == "__main__":
    unittest.main()
