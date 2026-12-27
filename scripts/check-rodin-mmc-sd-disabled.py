#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Guard MMC/SD MT6899 fail-closed (rodin 7.3, NAO-FLASHABLE, HW=0).

Furo que fecha: CONFIG_MMC_MTK=y existia sem prova de objeto no
mini-build (mtk-sd.o fora de OBJECTS, sem pin/no-ko) e os nos
mmc1/mmc2 (compatible mediatek,mt6899-mmc, sem binding/driver
upstream que case) so eram cobertos pela contagem generica de
status okay. Aqui: mmc1=SD (no-mmc,no-sdio), mmc2=SDIO
(no-mmc,no-sd,non-removable), ambos disabled nos dois DTS, sem
provider parcial (clocks/pinctrl/supply/cd-gpios = half-probe),
reg/irq/host-index/bus-width pinados, defconfig MMC/MMC_BLOCK/
MMC_MTK=y e mini-build compilando mtk-sd.o. Qualquer duvida=FAIL.
So le texto; nunca toca bloco/dispositivo.
"""
import argparse
import pathlib
import re
import sys

# label: (reg, irq, host-index, flags obrigatorias, flags proibidas)
UHS = {"cap-sd-highspeed", "sd-uhs-sdr12", "sd-uhs-sdr25",
       "sd-uhs-sdr50", "sd-uhs-sdr104", "sd-uhs-ddr50"}
# label: (reg, 2a janela, irq, host-index, flags, proibidas)
HOSTS = {
    "mmc1": ("0x11240000", "0x11ec0000", "705", "1",
             UHS | {"no-mmc", "no-sdio"},
             {"no-sd", "non-removable", "cap-sdio-irq"}),
    "mmc2": ("0x11242000", "0x11e60000", "706", "2",
             UHS | {"no-mmc", "no-sd", "non-removable", "cap-sdio-irq"},
             {"no-sdio"}),
}
PROVIDERS = ("clocks", "clock-names", "resets", "pinctrl-0", "pinctrl-names",
             "vmmc-supply", "vqmmc-supply", "cd-gpios", "wp-gpios",
             "eint-gpios", "mmc-pwrseq", "power-domains",
             "power-domain-names", "dmas", "dma-names", "iommus",
             "interrupts-extended")
# Allowlist EXATA (caca7/02): a denylist acima deixava passar cap
# inventada (cap-mmc-highspeed em host no-mmc, keep-power-in-suspend),
# provider fora da lista (assigned-clocks, pinctrl-1), prop duplicada
# (bus-width=<4> pinado + <8> depois, que vence no DT) e filho SDIO
# inventado. Qualquer prop/flag/filho fora do descrito = FAIL.
BASE_PROPS = {"compatible", "reg", "interrupts", "host-index",
              "bus-width", "max-frequency", "status"}
ALLOWED_PROPS = {"mmc1": BASE_PROPS | {"ocr-voltage"}, "mmc2": BASE_PROPS}


class Fail(Exception):
    pass


def node_blocks(text, label):
    """TODOS os blocos `label: mmc@...`/`&label` (2o override okay
    apos o disabled vencia no DT e passava: furo noite-0453/04)."""
    out = []
    for m in re.finditer(
            r"(?:^|\n)\s*(?:%s\s*:\s*mmc@\w+|&%s)\s*\{" % (label, label),
            text):
        depth, i = 0, text.index("{", m.start())
        for j in range(i, len(text)):
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            if depth == 0:
                out.append(text[i:j + 1])
                break
        else:
            raise Fail(f"no {label} sem fechar")
    if not out:
        raise Fail(f"no {label} ausente")
    return out


def node_block(text, label):
    blocks = node_blocks(text, label)
    if len(blocks) != 1:
        raise Fail(f"{label}: {len(blocks)} blocos != 1 (override extra)")
    return blocks[0]


def check_exact(src, label, blk):
    """Sem filho, sem prop/flag fora da allowlist, sem duplicada."""
    if blk.count("{") != 1:
        raise Fail(f"{src} {label}: no filho nao descrito (SDIO inventado?)")
    props = re.findall(r"(?m)^\s*([#a-z][a-z0-9#,-]*)\s*=", blk)
    if len(props) != len(set(props)):
        raise Fail(f"{src} {label}: prop duplicada {sorted(props)}")
    flags = re.findall(r"(?m)^\s*([a-z][a-z0-9-]*)\s*;", blk)
    if len(flags) != len(set(flags)):
        raise Fail(f"{src} {label}: flag duplicada {sorted(flags)}")
    if src == "rodin":  # override so reafirma disabled, nada mais
        if set(props) != {"status"} or flags:
            raise Fail(f"rodin {label}: override com props={sorted(props)} "
                       f"flags={sorted(flags)} != so status")
        return
    if set(props) != ALLOWED_PROPS[label]:
        raise Fail(f"{src} {label}: props {sorted(set(props))} != "
                   f"{sorted(ALLOWED_PROPS[label])} (inventada/ausente)")
    if set(flags) != HOSTS[label][4]:
        raise Fail(f"{src} {label}: flags {sorted(set(flags))} != "
                   f"{sorted(HOSTS[label][4])} (cap inventada/ausente)")


def check(root):
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    storage = (dtsdir / "mt6899-storage.dtsi").read_text()
    rodin = (dtsdir / "mt6899-rodin.dts").read_text()
    for src, text in (("storage", storage), ("rodin", rodin)):
        if "NAO-FLASHABLE" not in text and src == "storage":
            raise Fail("storage sem selo NAO-FLASHABLE")
        for label in HOSTS:
            for blk in node_blocks(text, label):
                check_exact(src, label, blk)
                st = re.findall(r'status\s*=\s*"([^"]*)"', blk)
                if st != ["disabled"]:
                    raise Fail(f"{src} {label} status={st} != [disabled]")
                for prop in PROVIDERS:
                    if re.search(r"(?m)^\s*%s\s*=" % re.escape(prop), blk):
                        raise Fail(f"{src} {label}: provider parcial {prop} "
                                   "sem prova (half-probe proibido)")
            node_block(text, label)  # exatamente 1 bloco por arquivo
    for label, (reg, reg2, irq, idx, need, ban) in HOSTS.items():
        blk = node_block(storage, label)
        for pin in (f'compatible = "mediatek,mt6899-mmc"',
                    f"reg = <0 {reg} 0 0x1000>", f"<0 {reg2} 0 0x1000>",
                    f"interrupts = <GIC_SPI {irq} IRQ_TYPE_LEVEL_HIGH>",
                    f"host-index = <{idx}>", "bus-width = <4>",
                    "max-frequency = <200000000>"):
            if pin not in blk:
                raise Fail(f"{label}: pin ausente {pin!r}")
        if label == "mmc1" and "ocr-voltage = <0x00070000>" not in blk:
            raise Fail("mmc1: ocr-voltage pin ausente/alterado")
        if label == "mmc2" and "ocr-voltage" in blk:
            raise Fail("mmc2: ocr-voltage nao descrito no vendor")
        flags = set(re.findall(r"(?m)^\s*([a-z][a-z0-9-]*)\s*;", blk))
        if not need <= flags:
            raise Fail(f"{label}: flags {sorted(need - flags)} ausentes")
        if flags & ban:
            raise Fail(f"{label}: flags proibidas {sorted(flags & ban)} "
                       "(SD x SDIO trocado)")
    compat = r'compatible\s*=\s*"mediatek,mt6899-mmc"'
    if len(re.findall(compat, storage)) != 2:
        raise Fail("storage: esperado exatamente 2 hosts mt6899-mmc")
    if re.findall(compat, rodin):
        raise Fail("rodin: host mmc redefinido fora do storage")
    defc = (root / "arch/arm64/configs/rodin_defconfig").read_text()
    for sym in ("CONFIG_MMC=y", "CONFIG_MMC_BLOCK=y", "CONFIG_MMC_MTK=y",
                "# CONFIG_PWRSEQ_EMMC is not set"):
        if not re.search(r"(?m)^%s$" % re.escape(sym), defc):
            raise Fail(f"defconfig: pin ausente {sym} (=m/off = sem prova)")
    mini = (root / "scripts/ci/mini-build.sh").read_text()
    for pin in ("drivers/mmc/host/mtk-sd.o", "mtk-sd.ko",
                "check-rodin-mmc-sd-disabled.py"):
        if pin not in mini:
            raise Fail(f"mini-build: {pin} ausente (objeto nao provado)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve()
                                          .parents[1]))
    a = ap.parse_args(argv)
    try:
        check(pathlib.Path(a.root))
    except (Fail, OSError) as e:
        print(f"FAIL mmc-sd: {e}", file=sys.stderr)
        return 1
    print("verify OK: mmc1(SD)/mmc2(SDIO) disabled, sem provider parcial, "
          "MMC_MTK=y com mtk-sd.o provado (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
