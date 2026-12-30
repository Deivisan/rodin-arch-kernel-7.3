#!/usr/bin/env python3
"""Checker fail-closed do objeto GPU skeleton rodin (7.3, HW=0).

NAO-FLASHABLE: valida texto offline, nao autoriza flash/reboot/
slot/UFS. O skeleton RODIN_MT6899_GPU tinha pin not-set mas nunca
era injetado/copiado/compilado no mini-build: pin por ausencia e
CI verde sem objeto. Este checker reprova se qualquer elo sumir:
inject Kconfig/Makefile, overlay da fonte, LATENT, OBJECTS
compile-only, pin not-set exato no .config, zero System.map/.ko,
checkpatch do .h, e os pins Panthor=m / Panfrost+Lima off /
skeleton off (Mali-G720 Valhall CSF = Panthor, nunca Panfrost JM).
Tambem reprova flip do no gpu, default y/m e acesso a HW na fonte
(MMIO/clk/regulator/firmware): compilar nao e habilitar. O conjunto
de linhas obj-* de cada Makefile do skeleton e exatamente a linha
pinada: obj-y/obj-m/obj-$(outro) extra (mesmo via continuacao com
barra) compilaria o skeleton incondicional com o pin not-set.

Uso: check-rodin-gpu-driver-build.py [--root <repo>]
Exit: 0 = PASS, 1 = FAIL (violacao), 2 = uso/IO.
"""
import argparse
import pathlib
import re
import sys

FILES = (
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/rodin-73-gpu-panthor.config",
    "arch/arm64/boot/dts/mediatek/mt6899-gpu.dtsi",
    "drivers/gpu/Makefile.rodin-mt6899-gpu",
    "drivers/gpu/rodin-mt6899-gpu/Kconfig",
    "drivers/gpu/rodin-mt6899-gpu/Makefile",
    "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c",
    "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.h",
    "scripts/ci/inject_mt6899_overlay.py",
    "scripts/ci/mini-build.sh",
)
PINS = {
    "CONFIG_DRM_PANTHOR": "m",
    "CONFIG_DRM_PANFROST": None,
    "CONFIG_DRM_LIMA": None,
    "CONFIG_RODIN_MT6899_GPU": None,
}
HW_TOKENS = ("ioremap", "clk_enable", "clk_prepare", "regulator_enable",
             "request_firmware", "devm_platform_ioremap",
             "pm_runtime_get", "reset_control_deassert",
             "writel", "readl", "writeq", "readq", "clk_get",
             "devm_clk", "regulator_get", "devm_regulator",
             "of_iomap", "devm_ioremap", "platform_get_resource",
             "firmware_request", "pm_runtime_enable",
             "reset_control_get")
# Compatibles reais (Panthor/G720 CSF e geracoes erradas): nenhum
# pode entrar no of_match do skeleton, so o -skeleton inventado.
REAL_COMPATIBLES = ("mediatek,mt6899-mali", "arm,mali-valhall-csf",
                    "arm,mali-valhall", "arm,mali-bifrost",
                    "arm,mali-g720")


def _obj_lines(text):
    """Linhas logicas obj-* do Makefile (continuacao unida).

    Qualquer linha comecando em obj- conta (atribuicao =, :=, +=,
    ?=, regra): so a pinada pode existir, senao um obj-y extra
    compila o skeleton mesmo com CONFIG_RODIN_MT6899_GPU not-set.
    """
    joined = re.sub(r"\\[ \t]*\r?\n", " ", text)
    return [ln.strip() for ln in joined.splitlines()
            if ln.strip().startswith("obj-")]


def _values(text, sym):
    return [m or "n" for m in re.findall(
        rf"^(?:{sym}=(.*)|# {sym} is not set)$", text, re.M)]


def check(texts):
    """texts: {relpath: conteudo}. Retorna lista de violacoes."""
    bad = []
    for rel in FILES:
        if not texts.get(rel, "").strip():
            bad.append(f"{rel}: ausente/vazio")
    if bad:
        return bad
    for rel in FILES[:2]:
        for sym, want in PINS.items():
            got = _values(texts[rel], sym)
            if got != [want or "n"]:
                bad.append(f"{rel}: {sym}={got} != pin {want or 'n'}")
    dtsi = re.sub(r"/\*.*?\*/|//[^\n]*", "",
                  texts["arch/arm64/boot/dts/mediatek/mt6899-gpu.dtsi"],
                  flags=re.S)
    if dtsi.count('status = "disabled";') != 1 or '"okay"' in dtsi:
        bad.append("mt6899-gpu.dtsi: no gpu nao esta disabled unico")
    frag = texts["drivers/gpu/Makefile.rodin-mt6899-gpu"]
    if _obj_lines(frag) != ["obj-$(CONFIG_RODIN_MT6899_GPU) += "
                             "rodin-mt6899-gpu/"]:
        bad.append("Makefile.rodin-mt6899-gpu: conjunto obj-* != "
                   "exatamente a linha pinada (obj-y extra compila "
                   "o skeleton incondicional)")
    kcfg = texts["drivers/gpu/rodin-mt6899-gpu/Kconfig"]
    if kcfg.count("config RODIN_MT6899_GPU") != 1:
        bad.append("Kconfig skeleton: config != 1")
    if not re.search(r"^\s*default n\s*$", kcfg, re.M):
        bad.append("Kconfig skeleton: sem default n exato")
    if re.search(r"^\s*default [ym]\b", kcfg, re.M):
        bad.append("Kconfig skeleton: default y/m liga sem prova")
    if re.search(r"^\s*(select|imply)\b", kcfg, re.M):
        bad.append("Kconfig skeleton: select/imply liga simbolo "
                   "(ex. DRM_PANFROST JM) sem prova")
    mk = texts["drivers/gpu/rodin-mt6899-gpu/Makefile"]
    if _obj_lines(mk) != ["obj-$(CONFIG_RODIN_MT6899_GPU) += "
                           "rodin_mt6899_gpu.o"]:
        bad.append("Makefile skeleton: conjunto obj-* != exatamente "
                   "a linha pinada (obj-y extra compila o skeleton "
                   "incondicional)")
    src = texts["drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c"]
    hdr = texts["drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.h"]
    for tok in HW_TOKENS:
        if tok in src or tok in hdr:
            bad.append(f"fonte skeleton: token de HW {tok}")
    if '"mediatek,mt6899-mali-gpu-skeleton"' not in src:
        bad.append("fonte skeleton: compatible skeleton sumiu")
    for compat in REAL_COMPATIBLES:
        if f'"{compat}"' in src:
            bad.append(f"fonte skeleton: bind no compatible real "
                       f"{compat} (flip/compete com Panthor)")
    if src.count(".compatible =") != 1:
        bad.append("fonte skeleton: of_match != 1 compatible")
    if re.search(r"return\s*\(?\s*0\s*\)?\s*;", src + hdr):
        bad.append("skeleton: return 0 (probe/gate sucesso)")
    if re.search(r"return\s+(?!-)", hdr):
        bad.append("gate skeleton: return nao-negativo")
    if "-RODIN_GPU_EOPNOTSUPP" not in hdr:
        bad.append("gate skeleton: pode retornar sucesso")
    inj = texts["scripts/ci/inject_mt6899_overlay.py"]
    for needle in ('"drivers/gpu/rodin-mt6899-gpu/Kconfig"',
                   '"drivers/gpu/Kconfig"', '"RODIN_MT6899_GPU"',
                   '"drivers/gpu/Makefile.rodin-mt6899-gpu"',
                   '"drivers/gpu/Makefile"'):
        if needle not in inj:
            bad.append(f"inject: sem {needle}")
    mini = texts["scripts/ci/mini-build.sh"]
    for needle in (
            '"RODIN_MT6899_GPU|drivers/gpu/rodin-mt6899-gpu/Kconfig|'
            'drivers/gpu/rodin-mt6899-gpu/Makefile|'
            'drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c,'
            'drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.h"',
            "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.o",
            '"# CONFIG_RODIN_MT6899_GPU is not set" "$OUT/.config"',
            '-name "rodin_mt6899_gpu.ko"',
            "check-rodin-gpu-driver-build.py",
            "check-rodin-gpu-mali-disabled.py",
            "latent_esperado_c=27",
            "latent_esperado_all=52",
            "checkpatch_esperado=76 # lane9: "
            "24 nomeados + 52 latentes .c+.h (wifi-bt rodin + gnss)",
            "# Latentes: 27 fontes / 25 simbolos",
            'echo "latentes OK: ${#LATENT[@]} simbolos '
            'desligados, ${#latent_c[@]} fontes .c '
            '(${#latent_all[@]} .c+.h) com fragmento/obj-"'):
        if needle not in mini:
            bad.append(f"mini-build: sem {needle}")
    lat = re.search(r"LATENT=\(\n(.*?)\n\)", mini, re.S)
    nlat = len(re.findall(r'^\t"', lat.group(1), re.M)) \
        if lat else -1
    if nlat != 25:
        bad.append(f"mini-build: LATENT {nlat} simbolos != 25 "
                   "(remedido pos-loteB)")
    if re.search(r"CONFIG_DRM_PANFROST=[ym]", mini + inj):
        bad.append("Panfrost ligado: geracao errada (JM != CSF)")
    return bad


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    texts = {}
    for rel in FILES:
        try:
            texts[rel] = (root / rel).read_text()
        except OSError as exc:
            print(f"FAIL io: {rel}: {exc}", file=sys.stderr)
            return 2
    bad = check(texts)
    for item in bad:
        print(f"FAIL gpu-driver-build: {item}", file=sys.stderr)
    if bad:
        return 1
    print("gpu-driver-build OK: objeto compile-only pinado, "
          "Panthor=m, Panfrost/Lima/skeleton off, no disabled, HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
