"""RPMSG estrangeiro QCOM/CROS fail-closed (NAO-FLASHABLE, HW=0).

Furo fechado: rodin_defconfig e seed-off.config ligavam
RPMSG_QCOM_GLINK_RPM=y, RPMSG_VIRTIO=y e CROS_EC_RPMSG=m sem
nenhum no glink/cros-ec-rpmsg no DTS MT6899 e com REMOTEPROC/
RPMSG_CHAR/RPMSG_CTRL off. Os pins off de QCOM/VIRTIO viviam so
no seed reconciliador fonte-unica (nao mergeado no build: o
mini-build consome so o defconfig), CROS_EC_RPMSG nao era
classificado pelo checker (family()=None, fora do canonico) e o
checker nao era chamado pelo mini-build nem pelo workflow:
--effective passava verde com os tres transportes ligados.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
OFF = ("RPMSG_QCOM_GLINK_RPM", "RPMSG_VIRTIO", "CROS_EC_RPMSG")


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "fonte_unica", ROOT / "scripts/check-rodin-power-fonte-unica.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestRpmsgExt(unittest.TestCase):
    def test_pins_off_exatos_defconfig_e_seed(self):
        for name in ("rodin_defconfig", "seed-off.config"):
            lines = (CONFIGS / name).read_text().splitlines()
            for sym in OFF:
                # linha exata ancorada: substring em comentario nao conta
                self.assertEqual(
                    lines.count(f"# CONFIG_{sym} is not set"), 1,
                    f"{name}: pin CONFIG_{sym} ausente/duplicado")
                self.assertFalse(
                    any(ln.startswith(f"CONFIG_{sym}=") for ln in lines),
                    f"{name}: CONFIG_{sym} ligado")

    def test_seed_fonte_unica_sem_pin_redundante(self):
        # Defconfig ja no canonico: pin no seed reconciliador vira
        # segunda fonte e o checker reprova como redundante.
        seed = (CONFIGS / "rodin-73-power-fonte-unica.config").read_text()
        for sym in OFF:
            self.assertNotIn(f"CONFIG_{sym}", seed, sym)

    def test_checker_classifica_e_reprova_mutacao(self):
        chk = load_checker()
        for sym in OFF:
            self.assertEqual(chk.family(sym), "pmdomain-scp", sym)
            self.assertIn(sym, chk.OFF)
        cfg = {s: v for s, v in chk.CANON.items()}
        errors = []
        chk.check_canon(cfg, "mut", errors, implicit_ok=False)
        self.assertEqual(errors, [])
        for sym, val in (("RPMSG_QCOM_GLINK_RPM", "y"),
                         ("RPMSG_VIRTIO", "y"),
                         ("CROS_EC_RPMSG", "m")):
            bad = dict(cfg, **{sym: val})
            errors = []
            chk.check_canon(bad, "mut", errors, implicit_ok=False)
            self.assertTrue(any(sym in e for e in errors), sym)
        sem_pin = dict(cfg)
        del sem_pin["CROS_EC_RPMSG"]
        errors = []
        chk.check_canon(sem_pin, "mut", errors, implicit_ok=False)
        self.assertTrue(any("CROS_EC_RPMSG" in e for e in errors))

    def test_mini_build_chama_checker(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn(
            'python3 "$ROOT/scripts/check-rodin-power-fonte-unica.py"'
            " --effective\n", mini)


if __name__ == "__main__":
    unittest.main()
