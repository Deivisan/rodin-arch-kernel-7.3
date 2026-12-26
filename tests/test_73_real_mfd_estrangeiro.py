"""MFD estrangeiro fail-closed (lane1838, NAO-FLASHABLE, HW=0).

Pin apagado/flipado ou espelho parcial em fragmento tem que
reprovar; checker tem que estar ligado no mini-build (CI).
"""
import importlib.util
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
FRAG = ROOT / "arch/arm64/configs/rodin-73-power-failclosed.config"
CHECKER = ROOT / "scripts/check-rodin-defconfig-power.py"
_spec = importlib.util.spec_from_file_location("powerchk", CHECKER)
CHK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CHK)
GOOD = DEFCONFIG.read_text()


def errors_of(text, label="defconfig", req=True, mirror=False):
    errors = []
    cfg = CHK.parse(text, label, errors)
    CHK.check_cfg(cfg, label, errors, require_explicit_off=req)
    if mirror:
        CHK.check_foreign_mfd_mirror(cfg, label, errors)
    return errors


class TestMfdEstrangeiro(unittest.TestCase):
    def test_pins_exatos_defconfig_e_fragmento(self):
        self.assertEqual(len(CHK.FOREIGN_MFD_OFF), 19)
        for path in (DEFCONFIG, FRAG):
            lines = path.read_text().splitlines()
            for sym in sorted(CHK.FOREIGN_MFD_OFF):
                self.assertEqual(
                    lines.count(f"# CONFIG_{sym} is not set"), 1,
                    f"{path.name}: pin exato CONFIG_{sym}")
        self.assertNotRegex(GOOD, r"(?m)^CONFIG_MFD_(?!MT6375_RODIN=m$)[A-Z0-9_]+=[ym]$")

    def test_checker_ligado_no_ci(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertEqual(mini.count(
            'python3 "$ROOT/scripts/check-rodin-defconfig-power.py"'
            ' --fragments "$ROOT/arch/arm64/configs"'), 1)
        wf = (ROOT / "scripts/ci/run-lane-tests.sh").read_text()
        self.assertIn("tests/test_73_real_*.py", wf)
        build = (ROOT / ".github/workflows/ci-build.yml").read_text()
        self.assertIn("scripts/ci/mini-build.sh", build)

    def test_pin_apagado_ou_falso_falha(self):
        self.assertEqual(errors_of(GOOD), [])
        for mut in ("", " (fake)"):
            bad = GOOD.replace("# CONFIG_MFD_MT6360 is not set",
                               "# CONFIG_MFD_MT6360 is not set" + mut
                               if mut else "", 1)
            self.assertTrue(errors_of(bad), repr(mut))
        sem_todos = re.sub(
            r"# CONFIG_MFD_(?!MT6685)[A-Z0-9_]+ is not set\n", "", GOOD)
        self.assertEqual(len(errors_of(sem_todos)), 19)

    def test_flip_e_membro_novo_falham(self):
        self.assertTrue(errors_of(GOOD.replace(
            "# CONFIG_MFD_MT6360 is not set", "CONFIG_MFD_MT6360=y")))
        self.assertTrue(errors_of(GOOD + "CONFIG_MFD_NOVO=m\n"))

    def test_espelho_parcial_fragmento_falha(self):
        frag = FRAG.read_text()
        self.assertEqual(errors_of(frag, "frag", False, True), [])
        self.assertTrue(errors_of(frag.replace(
            "# CONFIG_MFD_MT6360 is not set\n", ""), "frag", False, True))

    def test_mt6375_rodin_so_modulo(self):
        self.assertEqual(errors_of(
            "CONFIG_MFD_MT6375_RODIN=m\n", "x", False, True), [])
        self.assertTrue(errors_of(
            "CONFIG_MFD_MT6375_RODIN=y\n", "x", False, True))


if __name__ == "__main__":
    unittest.main()
