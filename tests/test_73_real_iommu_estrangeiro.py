#!/usr/bin/env python3
"""Lane1878: IOMMU/SMMU estrangeiro + core residual fail-closed.

NAO-FLASHABLE, HW=0. Guarda245 anti-Skipped: arquivo ausente e FAIL
(assert), nunca skipTest. Mutacoes provam default/select, pin sem
espelho, checker orfao e substring.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-iommu-estrangeiro.py"
CONFIGS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config",
           "arch/arm64/configs/rodin-73-iommu-ext.config")


def run(root):
    r = subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                       capture_output=True, text=True, timeout=30)
    return r.returncode, r.stdout + r.stderr


class IommuEstrangeiro1878(unittest.TestCase):
    def setUp(self):
        # anti-Skipped: sem checker/configs o teste FALHA, nao pula
        self.assertTrue(CHECKER.is_file(), f"checker ausente: {CHECKER}")
        for rel in CONFIGS:
            self.assertTrue((ROOT / rel).is_file(), f"ausente: {rel}")
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="l1878-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for rel in CONFIGS + ("scripts/ci/mini-build.sh",
                              "scripts/build-rodin-dtb.sh"):
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, dst)
        # fragmento vizinho minimo + DTS minimo mediatek
        (self.tmp / "arch/arm64/configs/rodin-73-apu.config").write_text(
            "# CONFIG_REMOTEPROC is not set\n")
        dts = self.tmp / "arch/arm64/boot/dts/mediatek"
        dts.mkdir(parents=True)
        (dts / "mt6899-rodin.dts").write_text(
            '/dts-v1/; / { compatible = "mediatek,mt6899"; };\n')
        (dts / "mt6899-iommu-smi.dtsi").write_text(
            '/ { iommu@0 { compatible = "mediatek,mt6899-disp-iommu";'
            ' status = "disabled"; }; };\n')

    def muta(self, rel, velho, novo):
        p = self.tmp / rel
        texto = p.read_text()
        self.assertEqual(texto.count(velho), 1, f"{rel}: {velho!r}")
        p.write_text(texto.replace(velho, novo, 1))

    def test_pristine_pass(self):
        rc, out = run(self.tmp)
        self.assertEqual(rc, 0, out)

    def test_default_select_core_religa_falha(self):
        # select futuro religando so o core (driver segue off)
        self.muta(CONFIGS[0], "# CONFIG_IOMMU_SUPPORT is not set",
                  "CONFIG_IOMMU_SUPPORT=y")
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_pin_sem_espelho_seed_falha(self):
        self.muta(CONFIGS[1], "# CONFIG_ARM_SMMU_QCOM is not set\n", "")
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_pin_sem_espelho_fragmento_falha(self):
        self.muta(CONFIGS[2], "# CONFIG_IOMMUFD is not set",
                  "CONFIG_IOMMUFD=m")
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_substring_pin_comentario_nao_conta(self):
        # texto do pin dentro de comentario maior nao e pin ancorado
        self.muta(CONFIGS[0], "# CONFIG_ARM_SMMU is not set",
                  "# nota: # CONFIG_ARM_SMMU is not set (substring)")
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_substring_simbolo_longo_nao_satisfaz_curto(self):
        # ARM_SMMU_V3 pinado nao cobre ARM_SMMU removido
        self.muta(CONFIGS[0], "# CONFIG_ARM_SMMU is not set\n", "")
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_simbolo_novo_fora_do_censo_falha(self):
        p = self.tmp / CONFIGS[0]
        p.write_text(p.read_text() + "CONFIG_NOVO_IOMMU_XYZ=y\n")
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_checker_orfao_sem_wiring_falha(self):
        self.muta("scripts/ci/mini-build.sh",
                  'python3 "$ROOT/scripts/'
                  'check-rodin-iommu-estrangeiro.py" --root "$ROOT"\n', "")
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_compatible_estrangeiro_falha_comentario_nao(self):
        dts = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
        dts.write_text(dts.read_text() + "/* arm,smmu-v3 citado */\n")
        self.assertEqual(run(self.tmp)[0], 0)
        dts.write_text(dts.read_text().replace(
            '"mediatek,mt6899"', '"arm,smmu-v3"'))
        self.assertNotEqual(run(self.tmp)[0], 0)

    # Lote 0453: scan DTS nao pode se limitar a mt6899*.dts*, nem
    # aceitar compatible concatenado/macro/mascarado por string.
    def test_include_nao_mt6899_estrangeiro_falha(self):
        dts = self.tmp / "arch/arm64/boot/dts/mediatek"
        (dts / "rodin-foreign.dtsi").write_text(
            'smmu@0 { compatible = "arm,smmu-v3"; };\n')
        with open(dts / "mt6899-rodin.dts", "a") as f:
            f.write('#include "rodin-foreign.dtsi"\n')
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_compatible_concatenado_e_macro_falha(self):
        dts = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
        base = dts.read_text()
        dts.write_text(base + 'smmu@0 { compatible = "arm," '
                              '"smmu-v3"; };\n')
        self.assertNotEqual(run(self.tmp)[0], 0)
        dts.write_text(base + '#define C "arm,smmu-v3"\n'
                              'smmu@0 { compatible = C; };\n')
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_mascara_string_comentario_falha(self):
        dts = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
        with open(dts, "a") as f:
            f.write('smmu@0 { model = "/*"; '
                    'compatible = "arm,smmu-v3"; nota = "*/"; };\n')
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_arch_estrangeiro_fragmento_falha(self):
        frag = self.tmp / "arch/arm64/configs/rodin-73-apu.config"
        frag.write_text(frag.read_text() + "CONFIG_ARCH_QCOM=y\n")
        self.assertNotEqual(run(self.tmp)[0], 0)

    def test_arquivo_ausente_falha_nao_skip(self):
        (self.tmp / CONFIGS[2]).unlink()
        self.assertNotEqual(run(self.tmp)[0], 0)


if __name__ == "__main__":
    unittest.main()
