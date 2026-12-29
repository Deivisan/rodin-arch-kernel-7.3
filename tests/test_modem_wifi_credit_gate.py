#!/usr/bin/env python3
"""Mutantes do gate modem-ccci/wifi-bt: original PASS, flip/
credito sem prova D8+HW FAIL, flip com prova verificada PASS."""
import hashlib
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-modem-wifi-credit-gate.py"

BASE = {
    "docs/subsystems/modem-ccci.md":
        "# modem-ccci\nEstado: NAO-FLASHABLE, HW=0.\n",
    "docs/subsystems/wifi-bt.md":
        "# wifi-bt\nEstado: NAO-FLASHABLE, HW=0.\n",
    "docs/GATES-E-PLACAR.md":
        "Hardware **0/190**, HW=0, ENABLE_ALLOWED=0\n",
    "AGENTS.md": "placar 162/190, teto 166/190, HW 0/190\n",
    "arch/arm64/boot/dts/mediatek/mt6899-modem.dtsi":
        'ccifdriver: ccifdriver@10209000 { status = "disabled"; };\n',
    "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi":
        'wifi: wifi@18000000 { status = "disabled"; };\n',
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts":
        '&wifi {\n\tstatus = "disabled";\n};\n',
    "arch/arm64/configs/rodin-73-modem-ccci-skeleton.config":
        "# CONFIG_MTK_CCCI_MT6899 is not set\n",
    "arch/arm64/configs/rodin-73-modem-failclosed.config":
        "# CONFIG_WWAN is not set\n# CONFIG_RMNET is not set\n"
        "# CONFIG_WWAN_DEBUGFS is not set\n",
    "arch/arm64/configs/rodin-73-wifi-bt.config":
        "# CONFIG_MTK_WIFI_BT_MT6899 is not set\n",
    "arch/arm64/configs/rodin-73-connsys.config":
        "# CONFIG_MTK_COMBO is not set\n"
        "# CONFIG_CFG80211 is not set\n"
        "# CONFIG_MAC80211 is not set\n# CONFIG_BT is not set\n"
        "# CONFIG_WLAN is not set\n",
    "arch/arm64/configs/rodin_defconfig": "CONFIG_ARM64=y\n",
}


def run(tree):
    return subprocess.run(
        [sys.executable, str(CHECKER), str(tree)],
        capture_output=True, text=True)


class CreditGate(unittest.TestCase):
    def tree(self, mutate=None):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = pathlib.Path(td.name)
        files = dict(BASE)
        if mutate:
            mutate(files)
        for rel, txt in files.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(txt)
        return root

    def assert_rc(self, mutate, rc):
        r = run(self.tree(mutate))
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)

    def test_original_pass(self):
        self.assert_rc(None, 0)

    def test_config_flip_modem_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "arch/arm64/configs/rodin_defconfig",
            "CONFIG_MTK_CCCI_MT6899=y\n"), 1)

    def test_config_flip_wifi_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "arch/arm64/configs/extra.config",
            "CONFIG_CFG80211=m\n"), 1)

    def test_dts_okay_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi",
            'wifi: wifi@18000000 { status = "okay"; };\n'), 1)

    def test_rodin_override_okay_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
            '&ccifdriver {\n\tstatus = "okay";\n};\n'), 1)

    def test_credit_claim_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "AGENTS.md", "modem-ccci creditado, HW 0/190\n"), 1)

    def test_hw_numerator_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "docs/GATES-E-PLACAR.md",
            "Hardware **1/190**, ENABLE_ALLOWED=0\n"), 1)

    def test_declared_removed_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "docs/subsystems/wifi-bt.md", "# wifi-bt\n"), 1)

    def test_pin_removed_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "arch/arm64/configs/rodin-73-wifi-bt.config", "# vazio\n"),
            1)

    def test_flip_with_verified_proof_pass(self):
        def mut(f):
            for kind in ("d8", "hw"):
                rel = f"docs/provas/wifi-{kind}.txt"
                f[rel] = f"prova {kind} rc=0\n"
            sha = {k: hashlib.sha256(
                f[f"docs/provas/wifi-{k}.txt"].encode()).hexdigest()
                for k in ("d8", "hw")}
            f["arch/arm64/configs/extra.config"] = \
                "CONFIG_CFG80211=m\n"
            f["docs/GATES-E-PLACAR.md"] = \
                "Hardware **1/190**, ENABLE_ALLOWED=1\n"
            f["docs/subsystems/wifi-bt.md"] = (
                "# wifi-bt\n"
                f"- prova-d8: docs/provas/wifi-d8.txt "
                f"sha256:{sha['d8']} rc=0\n"
                f"- prova-hw: docs/provas/wifi-hw.txt "
                f"sha256:{sha['hw']} rc=0\n")
        # modem segue declarado HW=0/disabled; wifi provado.
        # HW>0 no GATES tambem e cobrado do modem: sem prova dele
        # o gate reprova -- logo este caso espera FAIL ate o
        # numerador ser atribuido; ver test abaixo.
        self.assert_rc(mut, 1)

    def test_flip_with_proof_and_no_hw_claim_pass(self):
        def mut(f):
            for kind in ("d8", "hw"):
                f[f"docs/provas/wifi-{kind}.txt"] = f"{kind}\n"
            sha = {k: hashlib.sha256(
                f[f"docs/provas/wifi-{k}.txt"].encode()).hexdigest()
                for k in ("d8", "hw")}
            f["arch/arm64/configs/extra.config"] = \
                "CONFIG_CFG80211=m\n"
            f["docs/GATES-E-PLACAR.md"] = "ENABLE_ALLOWED=1\n"
            f["AGENTS.md"] = "placar 162/190\n"
            f["docs/subsystems/wifi-bt.md"] = (
                "# wifi-bt\n"
                f"- prova-d8: docs/provas/wifi-d8.txt "
                f"sha256:{sha['d8']} rc=0\n"
                f"- prova-hw: docs/provas/wifi-hw.txt "
                f"sha256:{sha['hw']} rc=0\n")
        self.assert_rc(mut, 0)

    # --- fail-closed: evasoes que o gate original aceitava ---
    def test_status_ok_sinonimo_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi",
            'wifi: wifi@18000000 { status = "ok"; };\n'), 1)

    def test_override_inline_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
            '&wifi { status = "okay"; };\n'), 1)

    def test_override_status_apos_filho_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
            '&wifi {\nchild {\nstatus = "disabled";\n};\n'
            'status = "okay";\n};\n'), 1)

    def test_config_em_subdir_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "arch/arm64/configs/sub/extra.config",
            "CONFIG_CFG80211=y\n"), 1)

    def test_agents_ausente_fail(self):
        self.assert_rc(lambda f: f.pop("AGENTS.md"), 1)

    def test_credito_multilinha_fail(self):
        self.assert_rc(lambda f: f.__setitem__(
            "AGENTS.md", "wifi-bt\ncreditado\n"), 1)

    def test_arg_extra_fail(self):
        r = subprocess.run(
            [sys.executable, str(CHECKER), str(self.tree()), "extra"],
            capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def _flip_com_prova(self, f, linhas, arquivos):
        f.update(arquivos)
        f["arch/arm64/configs/extra.config"] = "CONFIG_CFG80211=m\n"
        f["docs/GATES-E-PLACAR.md"] = "ENABLE_ALLOWED=1\n"
        f["AGENTS.md"] = "placar 162/190\n"
        f["docs/subsystems/wifi-bt.md"] = "# wifi-bt\n" + linhas

    def test_prova_mesmo_arquivo_d8_hw_fail(self):
        sha = hashlib.sha256(b"prova\n").hexdigest()
        linhas = (f"- prova-d8: docs/provas/p.txt sha256:{sha} rc=0\n"
                  f"- prova-hw: docs/provas/p.txt sha256:{sha} rc=0\n")
        self.assert_rc(lambda f: self._flip_com_prova(
            f, linhas, {"docs/provas/p.txt": "prova\n"}), 1)

    def test_prova_duplicada_fail(self):
        sha = {k: hashlib.sha256(f"{k}\n".encode()).hexdigest()
               for k in ("d8", "hw")}
        linhas = (f"- prova-d8: docs/provas/d8.txt "
                  f"sha256:{sha['d8']} rc=0\n"
                  f"- prova-d8: docs/provas/d8.txt "
                  f"sha256:{sha['d8']} rc=0\n"
                  f"- prova-hw: docs/provas/hw.txt "
                  f"sha256:{sha['hw']} rc=0\n")
        self.assert_rc(lambda f: self._flip_com_prova(
            f, linhas, {"docs/provas/d8.txt": "d8\n",
                        "docs/provas/hw.txt": "hw\n"}), 1)

    def test_prova_fora_da_arvore_fail(self):
        fora = []
        for kind in ("d8", "hw"):
            tf = tempfile.NamedTemporaryFile(
                "w", delete=False, suffix=f"-{kind}.txt")
            tf.write(f"{kind}\n")
            tf.close()
            fora.append(tf.name)
            self.addCleanup(pathlib.Path(tf.name).unlink, True)
        sha = {k: hashlib.sha256(f"{k}\n".encode()).hexdigest()
               for k in ("d8", "hw")}
        linhas = (f"- prova-d8: {fora[0]} sha256:{sha['d8']} rc=0\n"
                  f"- prova-hw: {fora[1]} sha256:{sha['hw']} rc=0\n")
        self.assert_rc(lambda f: self._flip_com_prova(f, linhas, {}), 1)


if __name__ == "__main__":
    unittest.main()
