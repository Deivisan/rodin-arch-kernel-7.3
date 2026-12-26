"""Mailbox/remoteproc estrangeiro fail-closed (NAO-FLASHABLE, HW=0).

Furo fechado: MAILBOX nao tinha pin no defconfig/seed (so no
fragmento SCP, nao mergeado) e providers estrangeiros ligavam o
core por menuconfig invisivel: ARM_MHU=y, PLATFORM_MHU=y,
MTK_ADSP_MBOX=m (+ MTK_ADSP_IPC=m, que depende do MBOX). O
checker fonte-unica nao classificava a familia (family()=None)
e nem era chamado pelo mini-build: --effective passava verde.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
OFF = ("ARM_MHU", "PLATFORM_MHU", "MTK_ADSP_MBOX",
       "MTK_ADSP_IPC")


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "fonte_unica", ROOT / "scripts/check-rodin-power-fonte-unica.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestRemoteprocMailbox(unittest.TestCase):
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

    def test_fragmento_scp_espelha_mailbox(self):
        frag = (CONFIGS / "rodin-73-scp-sensorhub.config").read_text()
        self.assertIn("\nCONFIG_MAILBOX=y\n", "\n" + frag)

    def test_checker_classifica_e_reprova_mutacao(self):
        chk = load_checker()
        for sym in OFF + ("MTK_CMDQ_MBOX", "QCOM_APCS_IPC_MBOX"):
            self.assertEqual(chk.family(sym), "mailbox-remoteproc", sym)
        for sym in OFF:
            self.assertIn(sym, chk.OFF)
        cfg = {s: v for s, v in chk.CANON.items()}
        errors = []
        chk.check_canon(cfg, "mut", errors, implicit_ok=False)
        self.assertEqual(errors, [])
        for sym, val in (("ARM_MHU", "y"), ("MTK_ADSP_IPC", "m")):
            bad = dict(cfg, **{sym: val})
            errors = []
            chk.check_canon(bad, "mut", errors, implicit_ok=False)
            self.assertTrue(any(sym in e for e in errors), sym)
        sem_pin = dict(cfg)
        del sem_pin["MAILBOX"]
        errors = []
        chk.check_canon(sem_pin, "mut", errors, implicit_ok=False)
        self.assertTrue(any("MAILBOX" in e for e in errors))

    def test_mini_build_chama_checker(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn(
            'python3 "$ROOT/scripts/check-rodin-power-fonte-unica.py"'
            " --effective\n", mini)


if __name__ == "__main__":
    unittest.main()
