#!/usr/bin/env python3
"""Foreign SND codec/machine families stay off, fail-closed.

NAO-FLASHABLE, HW=0, zero playback. The seed shipped 51 foreign
machine/codec symbols =m/=y in rodin_defconfig and its seed-off
mirror; the AFE checker matched none of them and no fragment
mirrored the block. Exact full-line pins (a comment mentioning a
pin does not count) must appear exactly once in all three files,
and no foreign symbol may be =y/=m in either full config.
SOUND/SND/SND_SOC_USB are other fronts and are not asserted here.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOC = ("FSL_ASRC FSL_MICFIL FSL_EASRC MT8183 "
       "MT8183_MT6358_TS3A227E_MAX98357A MT8183_DA7219_MAX98357A "
       "MT8188 MT8192 MT8195 MT8365 XILINX_I2S "
       "XILINX_AUDIO_FORMATTER XILINX_SPDIF SOF_TOPLEVEL SOF_OF "
       "SOF_MTK_TOPLEVEL SOF_MT8186 SOF_MT8195 AK4613 AK4619 "
       "DA7213 ES7134 ES7241 ES8316 ES8328_I2C GTM601 MAX98090 "
       "MSM8916_WCD_DIGITAL RT5640 RT5659 SIMPLE_AMPLIFIER "
       "SIMPLE_MUX TAS2552 TAS571X TLV320AIC32X4_I2C "
       "TLV320AIC3X_I2C WCD9335 WCD937X_SDW WCD939X_SDW WM8524 "
       "WM8904 WM8960 WM8962 WM8978 WSA881X WSA883X WSA884X "
       "NAU8822").split()
SYMS = [f"CONFIG_SND_SOC_{s}" for s in SOC] + [
    "CONFIG_SND_SIMPLE_CARD", "CONFIG_SND_AUDIO_GRAPH_CARD",
    "CONFIG_SND_AUDIO_GRAPH_CARD2"]
FILES = ("arch/arm64/configs/rodin_defconfig",
         "arch/arm64/configs/seed-off.config",
         "arch/arm64/configs/rodin-73-sndcodec-ext.config")


def check(root):
    fails = []
    if len(SYMS) != 51 or len(set(SYMS)) != 51:
        fails.append(f"symbol list broken: {len(SYMS)}")
    for rel in FILES:
        path = root / rel
        if not path.is_file() or not path.read_text().strip():
            fails.append(f"{rel}: missing or empty")
            continue
        lines = path.read_text().splitlines()
        for sym in SYMS:
            pin = f"# {sym} is not set"
            if lines.count(pin) != 1:
                fails.append(f"{rel}: pin {pin!r} x{lines.count(pin)}")
            if any(re.fullmatch(rf"{sym}=[ym]", ln.strip())
                   for ln in lines):
                fails.append(f"{rel}: {sym} enabled")
    # The checker that mini-build.sh actually runs must cover the
    # foreign families, not only MT6899/FS19xx.
    checker = root / "scripts/check-rodin-audio-afe-disabled.py"
    mini = root / "scripts/ci/mini-build.sh"
    if not checker.is_file() or "BAD_FOREIGN" not in checker.read_text():
        fails.append("checker lacks BAD_FOREIGN foreign guard")
    if not mini.is_file() or \
            "check-rodin-audio-afe-disabled.py" not in mini.read_text():
        fails.append("mini-build.sh does not run the audio checker")
    return fails


def main():
    fails = check(ROOT)
    for fail in fails:
        print(f"FAIL: {fail}", file=sys.stderr)
    if fails:
        return 1
    print("OK: 51 foreign snd codec/machine pins x3 files, "
          "none enabled, checker wired in mini-build")
    return 0


class SndcodecExtTest(unittest.TestCase):
    def test_pins_fail_closed(self):
        self.assertEqual(check(ROOT), [])


if __name__ == "__main__":
    unittest.main()
