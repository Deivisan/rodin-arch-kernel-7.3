#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Lane08 overlay coverage checker - kernel 7.3 rodin, NAO-FLASHABLE HW=0.

Audita, so leitura, se cada objeto MT6899 do overlay mini-build esta
coberto em TODAS as etapas: fonte, Makefile fragment, Kconfig fragment,
rodin_defconfig (=y, nunca =m), copia no overlay, OBJECTS, simbolo no
System.map, guarda anti-.ko e checkpatch. Objeto copiado mas sem
simbolo ligado = codigo morto que nunca compila: FAIL.

Uso: check-overlay-coverage.py [REPO]   (default: base consolidada)
Exit 0 = cobertura total; 1 = gap (lista impressa). Sem build/flash.
"""
import pathlib
import sys

REPO = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent

# objeto -> (fonte, makefile_frag, kconfig_frag, simbolo, simbolo_system_map)
OBJECTS = {
    "drivers/clk/mediatek/clk-mt6899.o": (
        "drivers/clk/mediatek/clk-mt6899.c",
        "drivers/clk/mediatek/Makefile.mt6899",
        "drivers/clk/mediatek/Kconfig.mt6899",
        "COMMON_CLK_MT6899", "clk_mt6899_top_probe"),
    "drivers/clk/mediatek/clk-mt6899-apmixedsys.o": (
        "drivers/clk/mediatek/clk-mt6899-apmixedsys.c",
        "drivers/clk/mediatek/Makefile.mt6899",
        "drivers/clk/mediatek/Kconfig.mt6899",
        "COMMON_CLK_MT6899", "clk_mt6899_apmixed_probe"),
    "drivers/pinctrl/mediatek/pinctrl-mt6899.o": (
        "drivers/pinctrl/mediatek/pinctrl-mt6899.c",
        "drivers/pinctrl/mediatek/Makefile.mt6899",
        "drivers/pinctrl/mediatek/Kconfig.mt6899",
        "PINCTRL_MT6899", "mt6899_pinctrl_probe"),
    "drivers/pinctrl/mediatek/mtk-eint-mt6899.o": (
        "drivers/pinctrl/mediatek/mtk-eint-mt6899.c",
        "drivers/pinctrl/mediatek/Makefile.mt6899",
        "drivers/pinctrl/mediatek/Kconfig.mt6899",
        "EINT_MTK_MT6899", "mtk_eint_mt6899_validate"),
}


def read(rel):
    p = REPO / rel
    return p.read_text() if p.is_file() and p.stat().st_size else ""


def main():
    defconfig = read("arch/arm64/configs/rodin_defconfig")
    mini = read("scripts/ci/mini-build.sh")
    fails = []
    for obj, (src, mk, kc, sym, map_sym) in OBJECTS.items():
        checks = {
            "fonte": bool(read(src)),
            "makefile-obj": any(obj.rsplit("/", 1)[1] in ln
                                and f"obj-$(CONFIG_{sym})" in ln
                                for ln in read(mk).splitlines()),
            "kconfig-config": f"config {sym}" in read(kc),
            # =y exato: =m ou ausente nao linka no Image (bool idem)
            "defconfig-=y": f"CONFIG_{sym}=y" in defconfig.splitlines(),
            "overlay-copia": src in mini,
            "mini-OBJECTS": obj in mini,
            "system.map": map_sym in mini,
            # bool nunca vira .ko; tristate exige guarda anti-.ko
            "anti-ko": (obj.rsplit("/", 1)[1][:-2] + ".ko" in mini
                        or f"config {sym}\n\tbool" in read(kc)),
            "checkpatch": f'"$ROOT/{src}"' in mini,
        }
        bad = [k for k, v in checks.items() if not v]
        print(f"{'PASS' if not bad else 'FAIL'} {obj} [{sym}]"
              + (f" gaps: {','.join(bad)}" if bad else ""))
        fails += [f"{obj}:{b}" for b in bad]
    # Dependencia pendurada: simbolo ligado depende de outro nao ligado
    # nem selecionado = Kconfig descarta em silencio (mini-build so
    # pega se a linha estiver no defconfig).
    kc_pin = read("drivers/pinctrl/mediatek/Kconfig.mt6899")
    if "depends on EINT_MTK" in kc_pin and "select EINT_MTK" not in kc_pin \
            and "CONFIG_EINT_MTK=y" not in defconfig.splitlines():
        print("FAIL dep: EINT_MTK_MT6899 depends on EINT_MTK, mas nada "
              "liga/seleciona EINT_MTK (defconfig/select ausentes)")
        fails.append("dep:EINT_MTK")
    print(f"RESULT {'PASS' if not fails else 'FAIL'} "
          f"({len(OBJECTS)} objetos, {len(fails)} gaps) NAO-FLASHABLE HW=0")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
