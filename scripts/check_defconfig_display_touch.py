#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Checker defconfig display/touch rodin 7.3 -- NAO-FLASHABLE, HW=0.

Fonte unica (orch3 lane 07):
  - arch/arm64/configs/rodin_defconfig: unica fonte do CI; so simbolos
    vanilla 7.3.11 (+ excecoes explicitas de cabecalho clk/pinctrl).
  - arch/arm64/configs/rodin-73-display-touch.config: unico fragmento
    display/touch; carrega os simbolos locais (Kconfig fragment nesta
    arvore) que nao podem entrar no defconfig ate pousarem na pinada.
Fragmentos antigos substituidos nao podem voltar (duplicidade foi a
origem do conflito): dsi/focal3683g/goodix-gt9916r/mipi-dphy/
mipi-pll/touch-focaltech/aw21024.

Politica touch: module-only. A peca do rodin e Goodix GT9916R em SPI1
(TOUCHSCREEN_GOODIX_BERLIN_SPI=m); TOUCHSCREEN_GOODIX legado e o
driver I2C gt9xx upstream, nao e a peca, e era o unico touch =y do
defconfig (heranca seed GKI) contra a politica (IRQ storm GPIO9:
controller que storma tem que ser descarregavel sem reboot).
Nenhum driver de touch =y; BERLIN_I2C off (sem fiacao I2C no rodin);
backlight PWM/GPIO e PWM_MTK_DISP off nas duas fontes (lane1796:
nenhum no backlight no DTS nem prop no binding do painel O10, mas
os modulos genericos =m probariam um no enabled solto);
FT3683G (2a fonte) =m; DSI/DPHY locais off (fail-closed, DTS
disabled); AW21024 =m. Simbolo promptless/select nunca vai em linha
direta (GOODIX_BERLIN_CORE, GENERIC_PHY*): savedefconfig omite e
merge_config so gera ruido/deriva.
"""
import argparse
import pathlib
import re
import sys

DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FRAGMENT = "arch/arm64/configs/rodin-73-display-touch.config"
SEED = "arch/arm64/configs/seed-off.config"
SUPERSEDED = (
    "rodin-73-dsi.config",
    "rodin-73-focal3683g.config",
    "rodin-73-goodix-gt9916r.config",
    "rodin-73-mipi-dphy.config",
    "rodin-73-mipi-pll.config",
    "rodin-73-touch-focaltech.config",
    "rodin-73-aw21024.config",
)
# Simbolos locais: Kconfig fragment nesta arvore, nao vanilla.
LOCAL = {
    "DRM_MEDIATEK_DSI_MT6899": "n",
    # DSC MT6899 (prox-0015): so pin not-set no fragmento, sem HW.
    "DRM_MEDIATEK_DISP_DSC_MT6899": "n",
    "TOUCHSCREEN_FOCALTECH_FT3683G": "m",
    "PHY_MTK_MIPI_DPHY_MT6899": "n",
    "LEDS_AW21024": "m",
}
# Excecao injetada (lane1771): o fragmento Kconfig.mt6899-dsi e
# injetado na arvore pinada pelo mini-build (como clk/pinctrl),
# entao o pin not-set PODE e DEVE estar no defconfig -- sem ele o
# esqueleto DSI nunca compilava nem era conferido no CI. So "n"
# nas duas fontes; =y/=m em qualquer uma e FAIL.
INJECTED_OFF = {"DRM_MEDIATEK_DSI_MT6899": "n"}
# Esperado identico nas duas fontes (vanilla + vendor bogus off).
SHARED = {
    "INPUT_TOUCHSCREEN": "y",
    "TOUCHSCREEN_GOODIX_BERLIN_SPI": "m",
    # Local, mas injetado pelo overlay do mini-build: entra no
    # defconfig (=m) p/ o objeto compilar no CI, igual clk/pinctrl.
    "TOUCHSCREEN_FOCALTECH_FT3683G": "m",
    "TOUCHSCREEN_GOODIX_BERLIN_I2C": "n",
    "TOUCHSCREEN_GOODIX": "n",
    "TOUCHSCREEN_FOCALTECH_TOUCH": "n",
    # Lane1796: backlight sem DT/binding medido; genericos off.
    "BACKLIGHT_PWM": "n",
    "BACKLIGHT_GPIO": "n",
    "PWM_MTK_DISP": "n",
    # Fbdev legado estrangeiro: sem GOP EFI/fbcon, display e DRM
    # (VT=y e console virtual, nao fbdev; ver check-rodin-vt-vkms.py).
    "FB": "n",
    "FB_EFI": "n",
    "LOGO": "n",
    "BACKLIGHT_QCOM_WLED": "n",
    "BACKLIGHT_LP855X": "n",
    "CROS_KBD_LED_BACKLIGHT": "n",
    # Display controller estrangeiro (nao-MT6899): off nas 2 fontes.
    "DRM_HDLCD": "n",
    "DRM_MALI_DISPLAY": "n",
    "DRM_KOMEDA": "n",
    "DRM_HISI_HIBMC": "n",
    "DRM_HISI_KIRIN": "n",
    "DRM_PL111": "n",
    "DRM_TIDSS": "n",
    "TOUCHSCREEN_ATMEL_MXT": "n",  # estrangeiro, sem no
    "TOUCHSCREEN_ILI210X": "n",  # estrangeiro, sem no
    "TOUCHSCREEN_ELAN": "n",  # estrangeiro, sem no
    "TOUCHSCREEN_EDT_FT5X06": "n",  # estrangeiro, sem no
    "TOUCHSCREEN_HIMAX_HX83112B": "n",  # estrangeiro, sem no
    # GPU Valhall: PANTHOR=m, estrangeiras off (lane1929/1917).
    "DRM_ETNAVIV": "n",
    "DRM_LIMA": "n",
    "DRM_NOUVEAU": "n",
    "DRM_PANFROST": "n",
    "DRM_PANTHOR": "m",
}
# Promptless/select: linha direta proibida nas duas fontes.
PROMPTLESS = ("TOUCHSCREEN_GOODIX_BERLIN_CORE", "GENERIC_PHY",
              "GENERIC_PHY_MIPI_DPHY")
# Unico touch ligado: peca SPI1 (+ 2a fonte local so no fragmento).
# Qualquer outro TOUCHSCREEN_*=y/m (seed/default/select) = FAIL.
ALLOWED_TOUCH = {
    ("defconfig", "TOUCHSCREEN_GOODIX_BERLIN_SPI", "m"),
    ("seed-off", "TOUCHSCREEN_GOODIX_BERLIN_SPI", "m"),
    ("fragmento", "TOUCHSCREEN_GOODIX_BERLIN_SPI", "m"),
    ("fragmento", "TOUCHSCREEN_FOCALTECH_FT3683G", "m"),
    ("defconfig", "TOUCHSCREEN_FOCALTECH_FT3683G", "m"),
    ("seed-off", "TOUCHSCREEN_FOCALTECH_FT3683G", "m"),
}
# Marcador ancorado no cabecalho: substring em comentario tardio
# nao prova NAO-FLASHABLE/HW=0 do arquivo.
MARKER_RE = re.compile(r"^#.*\bNAO-FLASHABLE\b.*\bHW=0\b", re.M)
SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.*)$")
UNSET_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def parse(text):
    """dict simbolo->valor ('n' p/ not set) + lista de duplicados."""
    out, dups = {}, []
    for line in text.splitlines():
        m = SET_RE.match(line) or UNSET_RE.match(line)
        if not m:
            continue
        sym = m.group(1)
        val = m.group(2) if m.re is SET_RE else "n"
        if sym in out:
            dups.append(sym)
        out[sym] = val
    return out, dups


def check(root):
    errs = []
    cfg_dir = root / "arch/arm64/configs"
    for name in SUPERSEDED:
        if (cfg_dir / name).exists():
            errs.append(f"fragmento substituido voltou: {name} "
                        f"(fonte unica e {FRAGMENT})")
    texts = {}
    for rel in (DEFCONFIG, SEED, FRAGMENT):
        p = root / rel
        if not p.is_file():
            errs.append(f"ausente: {rel}")
            continue
        texts[rel] = p.read_text()
        head = "\n".join(texts[rel].splitlines()[:5])
        if not MARKER_RE.search(head):
            errs.append(f"{rel}: sem marcador NAO-FLASHABLE/HW=0 "
                        f"no cabecalho")
    if len(texts) < 3:
        return errs
    defc, dups = parse(texts[DEFCONFIG])
    seed, sdups = parse(texts[SEED])
    frag, fdups = parse(texts[FRAGMENT])
    for label, dd in (("defconfig", dups), ("seed-off", sdups),
                      ("fragmento", fdups)):
        for sym in dd:
            errs.append(f"{label}: simbolo duplicado {sym}")
    # Conflito central + politica module-only.
    for sym, want in SHARED.items():
        for label, got in (("defconfig", defc), ("seed-off", seed),
                           ("fragmento", frag)):
            # FOCALTECH_TOUCH e bogus upstream: no defconfig a ausencia
            # e o off (linha direta derrubaria o CI fail-closed).
            if label in ("defconfig", "seed-off") and \
                    sym == "TOUCHSCREEN_FOCALTECH_TOUCH":
                if sym in got:
                    errs.append(f"defconfig: {sym} presente "
                                f"(bogus upstream, CI derruba)")
                continue
            if got.get(sym) != want:
                errs.append(f"{label}: {sym}={got.get(sym)!r} "
                            f"esperado {want!r}")
    for label, got in (("defconfig", defc), ("seed-off", seed),
                       ("fragmento", frag)):
        for sym, val in sorted(got.items()):
            if sym.startswith("TOUCHSCREEN_") and val == "y":
                errs.append(f"{label}: touch built-in {sym}=y "
                            f"(politica module-only)")
            if sym.startswith(("FB_", "FRAMEBUFFER")) and \
                    val in ("y", "m"):
                errs.append(f"{label}: fbdev legado {sym}={val} "
                            f"(sem GOP EFI/LK fb no DTS, display e DRM)")
            if sym.startswith("TOUCHSCREEN_") and val in ("y", "m") \
                    and (label, sym, val) not in ALLOWED_TOUCH:
                errs.append(f"{label}: touch estrangeiro {sym}={val} "
                            f"(allowlist BERLIN_SPI/FT3683G=m)")
            if sym in PROMPTLESS:
                errs.append(f"{label}: {sym} promptless/select em "
                            f"linha direta")
    # Locais: so no fragmento, no valor fail-closed.
    for sym, want in LOCAL.items():
        if defc.get(sym) not in (None, "n", want):
            errs.append(f"defconfig: simbolo local {sym}={defc.get(sym)} "
                        f"(so pin not-set fail-closed ou fragmento)")
        if defc.get(sym) not in (None, "n", want) or \
                seed.get(sym) not in (None, "n", want):
            errs.append(f"defconfig/seed-off: simbolo local {sym} "
                        f"ligado (so pin not-set ou fragmento)")
        if frag.get(sym) != want:
            errs.append(f"fragmento: {sym}={frag.get(sym)!r} "
                        f"esperado {want!r}")
    for sym, want in INJECTED_OFF.items():
        for label, got in (("defconfig", defc), ("fragmento", frag)):
            if got.get(sym) != want:
                errs.append(f"{label}: {sym}={got.get(sym)!r} "
                            f"esperado {want!r} (injetado, fail-closed)")
    # Fragmento enxuto: nada alem do contrato display/touch.
    extra = set(frag) - set(SHARED) - set(LOCAL) - set(INJECTED_OFF)
    for sym in sorted(extra):
        errs.append(f"fragmento: simbolo fora do contrato {sym}")
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    errs = check(pathlib.Path(args.root))
    for e in errs:
        print(f"FAIL {e}", file=sys.stderr)
    if errs:
        print(f"check_defconfig_display_touch: {len(errs)} falha(s)",
              file=sys.stderr)
        return 1
    print("check_defconfig_display_touch OK NAO-FLASHABLE HW=0 "
          "(GOODIX legado off, BERLIN_SPI=m, fonte unica)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
