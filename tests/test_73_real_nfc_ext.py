#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane1891: NFC estrangeiro residual fail-closed (NAO-FLASHABLE, HW=0).

Os 38 simbolos NFC nao-core da arvore pinada (v7.3.11: stack
DIGITAL/HCI/SHDLC/NCI_SPI/NCI_UART + drivers TRF7970A/MEI_PHY/SIM/
PORT100/VIRTUAL_NCI/FDP/PN544/PN533/PN532/MICROREAD/MRVL/ST21NFCA/
ST_NCI/NXP_NCI/S3FWRN5/S3FWRN82/ST95HF e transportes, incl.
select-only ocultos) tem que estar pinados off, ancorados, uma vez,
em rodin_defconfig + seed-off.config + rodin-73-i2c-spi.config.
Ausencia nao e off: default/select/regeneracao do seed decide.
Checker ligado no mini-build.sh; este teste roda no CI pelo glob
tests/test_73_real_*.py (o test_rodin_nfc_ese.py estava orfao).
Anti-Skipped (guarda245): arquivo ausente e FAIL, nunca skip.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-nfc-ese.py"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED = "arch/arm64/configs/seed-off.config"
FRAG = "arch/arm64/configs/rodin-73-i2c-spi.config"
MINI = "scripts/ci/mini-build.sh"


class NfcEstrangeiro1891(unittest.TestCase):
    def setUp(self):
        self.assertTrue(CHECKER.is_file(), f"checker ausente: {CHECKER}")
        for rel in (DEFCONFIG, SEED, FRAG, MINI):
            self.assertTrue((ROOT / rel).is_file(), f"ausente: {rel}")
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="l1891-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        shutil.copytree(ROOT / "arch/arm64/boot/dts/mediatek",
                        self.tmp / "arch/arm64/boot/dts/mediatek")
        shutil.copytree(ROOT / "arch/arm64/configs",
                        self.tmp / "arch/arm64/configs")
        (self.tmp / "drivers").mkdir()
        dst = self.tmp / MINI
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / MINI, dst)

    def run_checker(self):
        return subprocess.run([sys.executable, str(CHECKER), str(self.tmp)],
                              capture_output=True, text=True, timeout=60)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        t = p.read_text()
        self.assertEqual(t.count(old), 1, f"{rel}: ancora {old!r}")
        p.write_text(t.replace(old, new, 1))
        r = self.run_checker()
        self.assertNotEqual(r.returncode, 0,
                            f"mutacao aceita: {rel} {old!r} -> {new!r}\n"
                            + r.stdout + r.stderr)

    def test_pristine_pass_e_checker_ligado_no_mini_build(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        mini = (ROOT / MINI).read_text().splitlines()
        self.assertIn(
            'python3 "$ROOT/scripts/check-rodin-nfc-ese.py" "$ROOT"', mini)

    def test_pin_removido_default_select_falha(self):
        self.mutate(DEFCONFIG, "# CONFIG_NFC_PN544_I2C is not set\n", "")

    def test_pin_sem_espelho_seed_falha(self):
        self.mutate(SEED, "# CONFIG_NFC_ST_NCI_SPI is not set\n", "")

    def test_pin_sem_espelho_fragmento_falha(self):
        self.mutate(FRAG, "# CONFIG_NFC_TRF7970A is not set\n", "")

    def test_substring_em_comentario_nao_conta(self):
        self.mutate(DEFCONFIG, "# CONFIG_NFC_HCI is not set",
                    "# nota: # CONFIG_NFC_HCI is not set (substring)")

    def test_simbolo_longo_nao_cobre_curto(self):
        # PN544_I2C/PN544_MEI pinados nao cobrem PN544 removido
        self.mutate(DEFCONFIG, "# CONFIG_NFC_PN544 is not set\n", "")

    def test_duplicado_contraditorio_falha(self):
        p = self.tmp / DEFCONFIG
        p.write_text(p.read_text() + "CONFIG_NFC_VIRTUAL_NCI=m\n"
                     "CONFIG_NFC_VIRTUAL_NCI=n\n")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_malformado_com_comentario_falha(self):
        self.mutate(FRAG, "# CONFIG_NFC_PORT100 is not set",
                    "CONFIG_NFC_PORT100=m # smuggled")

    def test_simbolo_fora_do_censo_falha(self):
        p = self.tmp / DEFCONFIG
        p.write_text(p.read_text() + "CONFIG_NFC_NOVO_XYZ=n\n")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_estrangeiro_m_explicito_falha(self):
        self.mutate(SEED, "# CONFIG_NFC_MRVL_USB is not set",
                    "CONFIG_NFC_MRVL_USB=m")


if __name__ == "__main__":
    unittest.main()
