"""Lane1821: staging/binder OFF fail-closed (NAO-FLASHABLE, HW=0).

Executa de verdade os blocos lane1821 do scripts/ci/mini-build.sh
(preflight sobre o defconfig e gate sobre o .config resolvido)
contra copias mutadas: ligar binder/staging tem que derrubar.
"""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PINS = [
    "# CONFIG_STAGING is not set",
    "# CONFIG_GREYBUS is not set",
    "# CONFIG_GREYBUS_BEAGLEPLAY is not set",
    "# CONFIG_ANDROID_BINDER_IPC is not set",
    "# CONFIG_ANDROID_BINDER_IPC_RUST is not set",
    "# CONFIG_ANDROID_BINDERFS is not set",
]


def bloco(inicio, fim):
    linhas = (ROOT / "scripts/ci/mini-build.sh").read_text().splitlines()
    i = next(n for n, l in enumerate(linhas) if inicio in l)
    j = next(n for n, l in enumerate(linhas) if fim in l)
    return "\n".join(linhas[i:j + 1]) + "\n"


class StagingBinderFailClosed(unittest.TestCase):
    def roda(self, script, defconfig_txt, config_txt):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            (td / "rodin_defconfig").write_text(defconfig_txt)
            (td / ".config").write_text(config_txt)
            env = dict(os.environ, DEFCONFIG=str(td / "rodin_defconfig"),
                       OUT=str(td))
            return subprocess.run(["bash", "-c", "set -euo pipefail\n" + script],
                                  env=env, capture_output=True, text=True,
                                  timeout=30)

    def test_pins_nos_dois_configs(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/seed-off.config"):
            txt = (ROOT / rel).read_text()
            for pin in PINS:
                self.assertIn(pin + "\n", txt, f"{rel}: falta {pin}")
            for sym in ("CONFIG_STAGING", "CONFIG_GREYBUS",
                        "CONFIG_ANDROID_BINDER_IPC"):
                self.assertNotRegex(txt, rf"(?m)^{sym}=[ym]$", rel)

    def test_preflight_passa_e_pin_removido_falha(self):
        script = bloco("lane1821-preflight-inicio", "lane1821-preflight-fim")
        bom = (ROOT / "arch/arm64/configs/rodin_defconfig").read_text()
        self.assertEqual(self.roda(script, bom, "").returncode, 0)
        sem_pin = bom.replace("# CONFIG_ANDROID_BINDER_IPC is not set\n", "")
        r = self.roda(script, sem_pin, "")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pin lane1821 ausente", r.stderr)
        ligado = bom + "CONFIG_ANDROID_BINDER_IPC_RUST=y\n"
        self.assertNotEqual(self.roda(script, ligado, "").returncode, 0)

    def test_gate_config_limpo_passa(self):
        script = bloco("lane1821-gate-inicio", "lane1821-gate-fim")
        limpo = "# CONFIG_ANDROID_BINDER_IPC is not set\nCONFIG_NET=y\n"
        r = self.roda(script, "", limpo)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("staging/binder OFF OK", r.stdout)

    def test_gate_binder_ou_staging_ligado_falha(self):
        script = bloco("lane1821-gate-inicio", "lane1821-gate-fim")
        for mau in ("CONFIG_ANDROID_BINDER_IPC=y\n",
                    "CONFIG_ANDROID_BINDER_IPC_RUST=y\n",
                    "CONFIG_ANDROID_BINDERFS=y\n",
                    "CONFIG_STAGING=y\nCONFIG_GREYBUS=m\n",
                    'CONFIG_ANDROID_BINDER_DEVICES="binder,hwbinder"\n'):
            r = self.roda(script, "", mau)
            self.assertNotEqual(r.returncode, 0, mau)
            self.assertIn("FAIL lane1821", r.stderr)


if __name__ == "__main__":
    unittest.main()
