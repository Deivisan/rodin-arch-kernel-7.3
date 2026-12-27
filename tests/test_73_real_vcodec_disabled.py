"""VDEC/VENC/VPU MT6899 fail-closed (NAO-FLASHABLE, HW=0).

Positivo na arvore real; negativos mutando copia minima em tmp:
flip config, pin removido, no vdec inventado, dominio VDE presente,
checker desacoplado do mini-build. Cada mutacao tem que dar rc=2.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-vcodec-disabled.py"
KEEP = [
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/rodin-73-vcodec.config",
    "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "include/dt-bindings/power/mediatek,mt6899-power.h",
    "scripts/ci/mini-build.sh",
]


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True, timeout=30)


class TestVcodecDisabled(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="vcodec-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for rel in KEEP:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dst)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertIn(old, text, rel)
        p.write_text(text.replace(old, new, 1))

    def test_arvore_real_pass(self):
        self.assertEqual(run(ROOT).returncode, 0, run(ROOT).stderr)
        self.assertEqual(run(self.tmp).returncode, 0)

    def test_flip_vcodec_fragmento_falha(self):
        self.mutate("arch/arm64/configs/rodin-73-vcodec.config",
                    "# CONFIG_VIDEO_MEDIATEK_VCODEC is not set",
                    "CONFIG_VIDEO_MEDIATEK_VCODEC=y")
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_pin_removido_defconfig_falha(self):
        self.mutate("arch/arm64/configs/rodin_defconfig",
                    "# CONFIG_VIDEO_MEDIATEK_VPU is not set\n", "")
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_no_vdec_inventado_falha(self):
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
        p.write_text(p.read_text() + '\nvdec@0 { compatible = '
                     '"mediatek,mt6899-vcodec"; status = "disabled"; };\n')
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_dominio_vde_presente_falha(self):
        self.mutate("arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi",
                    "power-domain@a {",
                    "power-domain@5 { reg = <5>; };\n\tpower-domain@a {")
        self.assertEqual(run(self.tmp).returncode, 2)

    def append(self, rel, text):
        p = self.tmp / rel
        p.write_text(p.read_text() + text)

    def test_pd_ref_segunda_entrada_falha(self):
        self.append("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                    "\nx { power-domains = <&scpsys 1>, "
                    "<&hfrpsys 5>; };\n")
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_pd_ref_macro_falha(self):
        self.append("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                    "\nx { power-domains = <&hfrpsys "
                    "MT6899_POWER_DOMAIN_VEN1>; };\n")
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_reopen_hfrpsys_dominio_vde_falha(self):
        self.append("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                    "\n&hfrpsys { power-domain@5 { reg = <5>; }; };\n")
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_reg_divergente_dominio_ven_falha(self):
        self.mutate("arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi",
                    "power-domain@a {",
                    "power-domain@19 { reg = <7>; };\n"
                    "\tpower-domain@a {")
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_no_video_codec_inventado_falha(self):
        self.append("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                    '\nvideo-codec@0 { compatible = '
                    '"mediatek,mt6899-video-codec"; '
                    'status = "disabled"; };\n')
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_checker_orfao_falha(self):
        self.mutate("scripts/ci/mini-build.sh",
                    "check-rodin-vcodec-disabled.py", "check-removido.py")
        self.assertEqual(run(self.tmp).returncode, 2)


if __name__ == "__main__":
    unittest.main()
