#!/usr/bin/env python3
"""ALSA externo (USB-MIDI/HDMI/DP) fail-closed no rodin 7.3.

NAO-FLASHABLE, HW=0, zero playback. Complementa lane1798: aqui os
bridges HDMI/DP sem no DTS, PHYs HDMI/DP, gadget MIDI e DP altmode
ficam desligados no defconfig e espelhados no fragmento; o DTS nao
pode ganhar no HDMI/DP/bridge sem reautorizacao nominal.
"""
import pathlib, re, sys, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
OFF = ['CONFIG_DRM_ANALOGIX_ANX7625', 'CONFIG_DRM_I2C_ADV7511', 'CONFIG_DRM_CDNS_MHDP8546', 'CONFIG_DRM_MEDIATEK_DP', 'CONFIG_DRM_MEDIATEK_HDMI', 'CONFIG_DRM_MEDIATEK_HDMI_V2', 'CONFIG_PHY_MTK_HDMI', 'CONFIG_PHY_MTK_DP', 'CONFIG_USB_CONFIGFS_F_MIDI', 'CONFIG_TYPEC_DP_ALTMODE']
PINS_EXTRA = ['CONFIG_SND_SOC_HDMI_CODEC', 'CONFIG_USB_CONFIGFS_F_UAC1']

def cfg(p):
    d = {}
    for ln in p.read_text().splitlines():
        m = re.match(r"(CONFIG_\w+)=(.*)", ln)
        if m: d[m.group(1)] = m.group(2)
        m = re.match(r"# (CONFIG_\w+) is not set", ln)
        if m: d[m.group(1)] = "n"
    return d

def main():
    erros = []
    dc = cfg(ROOT / "arch/arm64/configs/rodin_defconfig")
    frag_p = ROOT / "arch/arm64/configs/rodin-73-alsa-ext.config"
    if not frag_p.exists():
        erros.append("fragmento rodin-73-alsa-ext.config ausente")
        frag = {}
    else:
        frag = cfg(frag_p)
    for s in OFF:
        if dc.get(s) != "n":
            erros.append(f"defconfig {s}={dc.get(s)!r}, esperado not set")
        if frag.get(s) != "n":
            erros.append(f"fragmento {s}={frag.get(s)!r}, esperado not set")
    for s in PINS_EXTRA:
        if frag.get(s) != "n":
            erros.append(f"fragmento pin {s}={frag.get(s)!r}, esperado not set")
        if dc.get(s) not in (None, "n"):
            erros.append(f"defconfig {s}={dc.get(s)!r} ligado")
    for rel in ("arch/arm64/boot/dts/mediatek/mt6899.dtsi",
                "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi"):
        txt = (ROOT / rel).read_text().lower()
        for termo in ("hdmi", "anx7625", "adv7511", "mhdp8546"):
            if termo in txt:
                erros.append(f"{rel} contem {termo!r} sem reautorizacao")
    if erros:
        print("FAIL alsa-ext:"); [print(" -", e) for e in erros]
        return 1
    print("PASS alsa-ext fail-closed (USB-MIDI/HDMI/DP off, HW=0)")
    return 0

class RodinAudioExtTest(unittest.TestCase):
    def test_fail_closed(self):
        self.assertEqual(main(), 0)


if __name__ == "__main__":
    unittest.main()
