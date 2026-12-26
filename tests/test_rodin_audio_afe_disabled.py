#!/usr/bin/env python3
"""Audio AFE MT6899 fail-closed: 6 nos disabled, zero playback.

NAO-FLASHABLE, HW=0.  Every mutation below is a flip/playback
attempt the checker must reject; none of this touches hardware.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_CHECK = ROOT / "scripts/check-rodin-audio-afe-disabled.py"
SH_CHECK = ROOT / "scripts/check-rodin-audio-afe-disabled.sh"
DTS_REL = "arch/arm64/boot/dts/mediatek"


def run_py(root):
    return subprocess.run(
        ["python3", str(PY_CHECK), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class AudioAfeDisabled(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="audio-afe-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / DTS_REL).mkdir(parents=True)
        for f in (ROOT / DTS_REL).glob("mt6899*.dts*"):
            shutil.copy(f, self.tmp / DTS_REL / f.name)
        cfg = self.tmp / "arch/arm64/configs"
        cfg.mkdir(parents=True)
        shutil.copy(ROOT / "arch/arm64/configs/rodin_defconfig",
                    cfg / "rodin_defconfig")
        self.soc = self.tmp / DTS_REL / "mt6899.dtsi"
        self.board = self.tmp / DTS_REL / "mt6899-rodin.dts"

    def mutate(self, path, old, new, count=1):
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, count))

    def assert_rejected(self, why):
        r = run_py(self.tmp)
        self.assertNotEqual(r.returncode, 0, f"{why}: {r.stdout}")
        self.assertIn("FAIL:", r.stderr, why)

    def test_base_real_passa(self):
        r = run_py(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("zero dai-link/DL0/FS19xx/IPIC", r.stdout)
        self.assertEqual(run_py(self.tmp).returncode, 0)

    def test_flip_soc_afe_okay(self):
        self.mutate(self.soc,
                    'afe: mt6899-afe-pcm@11050000 {\n'
                    '\t\t\tcompatible = "mediatek,mt6899-sound";\n'
                    '\t\t\treg = <0 0x11050000 0 0x10000>;\n'
                    '\t\t\tinterrupts = <GIC_SPI 701 IRQ_TYPE_LEVEL_HIGH>;\n'
                    '\t\t\t#address-cells = <2>;\n'
                    '\t\t\t#size-cells = <2>;\n'
                    '\t\t\tstatus = "disabled";',
                    'afe: mt6899-afe-pcm@11050000 {\n'
                    '\t\t\tcompatible = "mediatek,mt6899-sound";\n'
                    '\t\t\treg = <0 0x11050000 0 0x10000>;\n'
                    '\t\t\tinterrupts = <GIC_SPI 701 IRQ_TYPE_LEVEL_HIGH>;\n'
                    '\t\t\t#address-cells = <2>;\n'
                    '\t\t\t#size-cells = <2>;\n'
                    '\t\t\tstatus = "okay";')
        self.assert_rejected("flip afe SoC")

    def test_flip_board_sound_okay(self):
        self.mutate(self.board, '&sound {\n\tstatus = "disabled";',
                    '&sound {\n\tstatus = "okay";')
        self.assert_rejected("flip sound board")

    def test_flip_board_afe_clk_e_btcvsd(self):
        for label in ("afe_clk", "audio_sram", "btcvsd_snd",
                      "snd_audio_dsp"):
            with self.subTest(label=label):
                orig = self.board.read_text()
                self.mutate(self.board,
                            f'&{label} {{\n\tstatus = "disabled";',
                            f'&{label} {{\n\tstatus = "okay";')
                self.assert_rejected(f"flip board {label}")
                self.board.write_text(orig)

    def test_status_ausente_ou_typo(self):
        orig = self.soc.read_text()
        self.mutate(self.soc,
                    'compatible = "mediatek,snd-audio-dsp";\n'
                    '\t\tstatus = "disabled";',
                    'compatible = "mediatek,snd-audio-dsp";')
        self.assert_rejected("sem status snd-audio-dsp")
        self.soc.write_text(orig)
        self.mutate(self.board, '&afe {\n\tstatus = "disabled";',
                    '&afe {\n\tstatus = "ok";')
        self.assert_rejected('status "ok" nao e disabled')

    def test_dai_link_child(self):
        self.mutate(self.soc, '\t\tmediatek,ipm = <1>;\n\t\tstatus',
                    '\t\tmediatek,ipm = <1>;\n'
                    '\t\tdai-link@0 { reg = <0>; };\n\t\tstatus')
        self.assert_rejected("dai-link filho do sound")

    def test_dl0_clock_names(self):
        self.mutate(self.soc, 'compatible = "mediatek,mt6899-sound";',
                    'compatible = "mediatek,mt6899-sound";\n'
                    '\t\t\tclock-names = "DL0";')
        self.assert_rejected("DL0 clock-names")

    def test_fs19xx_amp_node(self):
        self.board.write_text(self.board.read_text() +
                              '\n&i2c0 { fs19xx@34 { compatible = '
                              '"foursemi,fs19xx"; status = "okay"; }; };\n')
        self.assert_rejected("FS19xx amp")

    def test_ipic_ausente(self):
        self.mutate(self.soc, "mediatek,ipm = <1>;",
                    "mediatek,ipm = <1>;\n\t\tmediatek,ipic = <&afe>;")
        self.assert_rejected("IPIC property")

    def test_playback_prop_e_child_generico(self):
        orig = self.soc.read_text()
        self.mutate(self.soc, 'compatible = "mediatek,mtk-btcvsd-snd";',
                    'compatible = "mediatek,mtk-btcvsd-snd";\n'
                    '\t\t\tplayback-path = <1>;')
        self.assert_rejected("playback prop")
        self.soc.write_text(orig)
        self.mutate(self.soc, 'compatible = "mediatek,mtk-btcvsd-snd";',
                    'compatible = "mediatek,mtk-btcvsd-snd";\n'
                    '\t\t\tchild@0 { reg = <0>; };')
        self.assert_rejected("child generico btcvsd")

    def test_clocks_consumer_afe_clk(self):
        self.mutate(self.soc, 'compatible = "mediatek,mt6899-sound";',
                    'compatible = "mediatek,mt6899-sound";\n'
                    '\t\t\tclocks = <&afe_clk 1>;')
        self.assert_rejected("clocks=<&afe_clk> consumer")

    def test_override_duplicado_e_definicao_duplicada(self):
        orig = self.board.read_text()
        self.board.write_text(orig + '\n&afe { status = "okay"; };\n')
        self.assert_rejected("segundo override &afe")
        self.board.write_text(orig)
        self.soc.write_text(self.soc.read_text() +
                            '\n/ { afe: x@0 { status = "okay"; }; };\n')
        self.assert_rejected("segunda definicao afe:")

    def test_defconfig_driver_audio(self):
        cfg = self.tmp / "arch/arm64/configs/rodin_defconfig"
        for sym in ("CONFIG_SND_SOC_MT6899=y",
                    "CONFIG_SND_SOC_MT6899_AFE=m",
                    "CONFIG_SND_SOC_FS19XX=m",
                    "CONFIG_SND_SOC_MT6368=y"):
            with self.subTest(sym=sym):
                orig = cfg.read_text()
                cfg.write_text(orig + sym + "\n")
                self.assert_rejected(sym)
                cfg.write_text(orig)

    def test_arquivo_vazio_ou_ausente(self):
        orig = self.soc.read_text()
        self.soc.write_text("")
        self.assert_rejected("dtsi vazio")
        self.soc.write_text(orig)
        self.board.unlink()
        self.assert_rejected("rodin.dts ausente")

    def test_hooks_build_e_mini(self):
        build = (ROOT / "scripts/build-rodin-dtb.sh").read_text()
        self.assertIn("check-rodin-audio-afe-disabled.py", build)
        self.assertIn("check-rodin-audio-afe-disabled.sh", build)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-audio-afe-disabled.py", mini)
        for script, shell in ((SH_CHECK, "sh"),
                              (ROOT / "scripts/build-rodin-dtb.sh", "bash"),
                              (ROOT / "scripts/ci/mini-build.sh", "bash")):
            r = subprocess.run([shell, "-n", str(script)],
                               capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, f"{script}: {r.stderr}")

    def _mock_dtb(self, flip=None, dump="clean"):
        bindir = self.tmp / "bin"
        bindir.mkdir(exist_ok=True)
        (bindir / "fdtget").write_text(
            "#!/bin/sh\n"
            f'[ "$2" = "{flip}" ] && echo okay || echo disabled\n')
        (bindir / "fdtdump").write_text(
            "#!/bin/sh\n"
            + ('echo "dai-link@0 { };"\n' if dump == "dai"
               else 'echo "sound { status = \\"disabled\\"; };"\n'))
        for f in bindir.iterdir():
            f.chmod(0o755)
        dtb = self.tmp / "fake.dtb"
        dtb.write_bytes(b"\xd0\x0d\xfe\xed")
        env = dict(os.environ, PATH=f"{bindir}:/usr/bin:/bin")
        return subprocess.run(["sh", str(SH_CHECK), str(dtb)],
                              capture_output=True, text=True,
                              timeout=30, env=env)

    def test_sh_dtb_mock_passa_e_rejeita(self):
        self.assertEqual(self._mock_dtb().returncode, 0)
        r = self._mock_dtb(flip="/soc/mt6899-afe-pcm@11050000")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("want disabled", r.stderr)
        r = self._mock_dtb(flip="/sound")
        self.assertNotEqual(r.returncode, 0)
        r = self._mock_dtb(dump="dai")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("dai-link", r.stderr)

    def test_sh_sem_dtb_ou_sem_fdtget(self):
        r = subprocess.run(["sh", str(SH_CHECK),
                            str(self.tmp / "nada.dtb")],
                           capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0)
        dtb = self.tmp / "fake.dtb"
        dtb.write_bytes(b"x")
        empty = self.tmp / "empty-bin"
        empty.mkdir()
        r = subprocess.run(["/bin/sh", str(SH_CHECK), str(dtb)],
                           capture_output=True, text=True, timeout=30,
                           env=dict(os.environ, PATH=str(empty)))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("fdtget not found", r.stderr)

    def test_defconfig_sem_pin_afe_off(self):
        # Ausencia do pin nao pode passar: default/select futuro
        # ligaria o AFE sem tocar no defconfig (zero playback).
        cfg = self.tmp / "arch/arm64/configs/rodin_defconfig"
        pin = "# CONFIG_SND_SOC_MT6899_AFE is not set\n"
        self.assertIn(pin, cfg.read_text())
        cfg.write_text(cfg.read_text().replace(pin, "", 1))
        self.assert_rejected("pin AFE off removido")


if __name__ == "__main__":
    unittest.main()
