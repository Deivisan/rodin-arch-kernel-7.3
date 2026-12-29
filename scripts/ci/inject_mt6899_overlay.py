#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Injeta fragmentos Kconfig/Makefile MT6899 na arvore pinada.

NAO-FLASHABLE, HW=0. Fail-closed e idempotente: marcador ausente,
simbolo duplicado/divergente, fragmento sem linha obj- ou com linha
obj- duplicada derruba o mini-build em vez de linkar pela metade.

Um fragmento pode ter varias linhas obj- (pinctrl: pinctrl-mt6899.o
built-in + mtk-eint-mt6899.o data-only, simbolo desligado no
defconfig); todas sao injetadas, nenhuma e descartada em silencio.
"""
import pathlib
import re
import sys


def inject_kconfig(root, tree, frag_rel, target_rel, symbol,
                   terminator="endmenu"):
    """terminator=endmenu|endif: injeta antes do fechamento final.
    terminator=None: append EOF (Kconfig sem menu), fail-closed se
    houver if/menu aberto herdando condicao alheia."""
    frag = (root / frag_rel).read_text()
    body = frag[frag.index("config " + symbol):]
    target = tree / target_rel
    if not target.is_file():
        # Fixture/arvore minima sem o pai (ufs/host): criar
        # vazio e injetar; simbolo segue off, HW=0.
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("")
    text = target.read_text()
    if ("config " + symbol) in text:
        if body.strip() not in text:
            sys.exit(f"FAIL Kconfig: {symbol} ja existe diferente "
                     f"em {target_rel}")
        return
    stripped = text.rstrip()
    if terminator is None:
        opens = sum(1 for ln in text.splitlines()
                    if ln.startswith(("if ", "menu ")))
        closes = sum(1 for ln in text.splitlines()
                     if ln.strip().split("#")[0].strip()
                     in ("endif", "endmenu"))
        if opens > closes:
            sys.exit(f"FAIL Kconfig: {target_rel} sem endmenu e com "
                     f"if/menu aberto ({opens} aberturas, {closes} fechos)")
        target.write_text(stripped + "\n\n" + body.rstrip() + "\n")
        return
    real = next((t for t in (terminator, "endif", "endmenu")
                 if stripped.endswith(t)), None)
    if real is None:
        sys.exit(f"FAIL Kconfig: {target_rel} nao termina em "
                 f"{terminator}")
    head = stripped[: -len(real)].rstrip() + "\n\n"
    target.write_text(head + body.rstrip() + "\n\n" + real + "\n")


def inject_kconfig_before_endmenu(root, tree, frag_rel, target_rel, symbol):
    """drivers/leds/Kconfig fecha com endmenu+endif: inserir antes do
    ultimo endmenu (dentro do menu/if), fail-closed se ausente."""
    frag = (root / frag_rel).read_text()
    body = frag[frag.index("config " + symbol):].strip()
    target = tree / target_rel
    text = target.read_text()
    if ("config " + symbol) in text:
        if body not in text:
            sys.exit(f"FAIL Kconfig: {symbol} ja existe diferente "
                     f"em {target_rel}")
        return
    marker = "\nendmenu\n"
    if marker not in text:
        sys.exit(f"FAIL Kconfig: {target_rel} sem endmenu")
    head, _, tail = text.rpartition(marker)
    target.write_text(head + "\n\n" + body + "\n" + marker + tail)


def inject_makefile(root, tree, frag_rel, target_rel):
    # Alem de obj-: parte de objeto composto ("<obj>-y :=") tambem
    # tem que viajar, senao o .o composto linka vazio em silencio
    # (camera: objeto = fonte rodin_camera.o).
    import re
    lines = [ln for ln in (root / frag_rel).read_text().splitlines()
             if ln.startswith("obj-")
             or re.match(r"[A-Za-z0-9_-]+-(y|objs)\s*[:+]?=", ln)]
    if not lines:
        sys.exit(f"FAIL Makefile: {frag_rel} sem linha obj-")
    if len(lines) != len(set(lines)):
        sys.exit(f"FAIL Makefile: {frag_rel} com linha obj- duplicada")
    target = tree / target_rel
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("")
    existing = target.read_text().splitlines()
    missing = [ln for ln in lines if ln not in existing]
    if missing:
        target.write_text(target.read_text().rstrip() + "\n"
                          + "\n".join(missing) + "\n")


def inject_audio_compile_only(tree):
    """Descida compile-only em sound/soc/mediatek/mt6899/.

    Forma real da pinada v7.3.11 (medida, nao assumida): o
    Makefile raiz NAO tem linha sound/; quem desce e o Kbuild
    raiz, com "obj-y += sound/" incondicional.  Dentro de
    sound/, a descida p/ soc/ e "obj-$(CONFIG_SND) += ... soc/"
    (continuacao de linha) -- com SOUND/SND/SND_SOC off ela nao
    desce, e o single-target dos 3 objetos nao existe.  Por
    isso a unica injecao e o marcador obj-y direto p/ o subdir
    mt6899 em sound/Makefile; Kbuild e a linha CONFIG_SND sao
    conferidos exatos (ausente/duplicado/forma velha
    via CONFIG_SOUND no Makefile raiz = FAIL, sem fallback).
    Nada aqui liga som: os obj-$(CONFIG_SND_SOC_*) do subdir
    seguem off, nenhum objeto entra no Image nem vira .ko
    (guarda no mini-build), zero playback (HW=0).
    """
    subdir_mk = tree / "sound/soc/mediatek/mt6899/Makefile"
    if not subdir_mk.is_file() or not subdir_mk.read_text().strip():
        sys.exit("FAIL audio: Makefile do subdir mt6899 ausente "
                 "no overlay (cp do mini-build nao rodou)")
    # Forma velha/assumida ou marcador obsoleto em qualquer um
    # dos dois arquivos raiz = arvore divergente, nao injetar.
    stale = re.compile(
        r"^obj-\$\(CONFIG_SOUND\)[ \t]*\+=[ \t]*sound/",
        re.M)
    for rel in ("Makefile", "Kbuild"):
        f = tree / rel
        if f.is_file() and (stale.search(f.read_text())
                            or "obj-y += sound/ # rodin" in
                            f.read_text()):
            sys.exit(f"FAIL audio: forma obsoleta de descida "
                     f"sound/ em {rel} (pinada usa Kbuild obj-y)")
    kbuild = tree / "Kbuild"
    if not kbuild.is_file():
        sys.exit("FAIL audio: Kbuild raiz ausente na pinada")
    hits = re.findall(r"^obj-y[ \t]+\+=[ \t]*sound/[ \t]*$",
                      kbuild.read_text(), re.M)
    if len(hits) != 1:
        sys.exit(f"FAIL audio: obj-y += sound/ x{len(hits)} "
                 f"no Kbuild pinado, esperado 1")
    snd = tree / "sound/Makefile"
    if not snd.is_file():
        sys.exit("FAIL audio: sound/Makefile ausente na pinada")
    stext = snd.read_text()
    snd_hits = re.findall(
        r"^obj-\$\(CONFIG_SND\)[ \t]*\+="
        r"(?:[^\n]*\\\n)*[^\n]*\bsoc/",
        stext, re.M)
    if len(snd_hits) != 1:
        sys.exit(f"FAIL audio: obj-$(CONFIG_SND) += ... soc/ "
                 f"x{len(snd_hits)} em sound/Makefile pinado, "
                 f"esperado 1")
    if re.search(r"^obj-y[ \t]*\+=[ \t]*soc/[ \t]*$",
                 stext, re.M):
        sys.exit("FAIL audio: obj-y += soc/ generico em "
                 "sound/Makefile (descida ampla, flip?)")
    line = "obj-y += soc/mediatek/mt6899/ # rodin-audio-compile-only"
    count = stext.splitlines().count(line)
    if count > 1:
        sys.exit("FAIL audio: descida mt6899 duplicada em "
                 "sound/Makefile")
    if count == 0:
        snd.write_text(stext.rstrip() + "\n" + line + "\n")

def ensure_mediatek_misc_parent(tree):
    """Pai drivers/misc/mediatek/ nao existe na pinada v7.3.11.

    Sem Kconfig/Makefile pai o inject do CCCI morria com
    FileNotFoundError e, mesmo criando so o pai, nada ligava em
    drivers/misc (simbolo invisivel, descida inexistente).
    Cria o pai quando ausente e liga source/obj-y em
    drivers/misc, idempotente e fail-closed em duplicidade.
    Nao liga nada: MTK_CCCI_MT6899 segue off (fragmento skeleton
    pinado not-set, nos DTS disabled, probe -ENODEV, HW=0);
    obj-y so desce, quem compila e o obj-$(CONFIG_...) do ccci/.
    """
    parent = tree / "drivers/misc/mediatek"
    parent.mkdir(parents=True, exist_ok=True)
    kconfig = parent / "Kconfig"
    if not kconfig.is_file():
        kconfig.write_text(
            "# SPDX-License-Identifier: GPL-2.0\n"
            "# Pai criado pelo overlay rodin: a pinada v7.3.11 nao\n"
            "# tem drivers/misc/mediatek/. NAO-FLASHABLE, HW=0.\n\n"
            'menu "MediaTek misc drivers"\n\nendmenu\n')
    makefile = parent / "Makefile"
    if not makefile.is_file():
        makefile.write_text(
            "# SPDX-License-Identifier: GPL-2.0\n"
            "# Pai criado pelo overlay rodin (pinada sem este dir).\n"
            "# obj-y so desce p/ ccci/; CCCI segue off, HW=0.\n")
    misc_k = tree / "drivers/misc/Kconfig"
    if not misc_k.is_file():
        sys.exit("FAIL Kconfig: drivers/misc/Kconfig ausente "
                 "na pinada (sem onde ligar mediatek/)")
    src = 'source "drivers/misc/mediatek/Kconfig"'
    ktext = misc_k.read_text()
    if ktext.splitlines().count(src) > 1:
        sys.exit("FAIL Kconfig: source mediatek duplicado em "
                 "drivers/misc/Kconfig")
    if src not in ktext.splitlines():
        marker = "\nendmenu\n"
        if marker in ktext:
            head, _, tail = ktext.rpartition(marker)
            misc_k.write_text(head + "\n" + src + "\n"
                              + marker + tail)
        else:
            misc_k.write_text(ktext.rstrip() + "\n\n"
                              + src + "\n")
    misc_mk = tree / "drivers/misc/Makefile"
    if not misc_mk.is_file():
        sys.exit("FAIL Makefile: drivers/misc/Makefile ausente "
                 "na pinada (sem onde ligar mediatek/)")
    line = "obj-y += mediatek/"
    mtext = misc_mk.read_text()
    if mtext.splitlines().count(line) > 1:
        sys.exit("FAIL Makefile: descida mediatek duplicada em "
                 "drivers/misc/Makefile")
    if line not in mtext.splitlines():
        misc_mk.write_text(mtext.rstrip() + "\n" + line + "\n")


def inject_camera_compile_only(root, tree):
    """Camera skeleton compile-only (lane18): sem injetar, o
    simbolo nao existe na pinada, o pin not-set do defconfig
    passa por ausencia e rodin_camera.c nunca compila (guard de
    probe sem prova). Injetar nao liga nada: simbolo segue off
    (depends VIDEO_DEV/MEDIA_PLATFORM_SUPPORT off), nos DTS
    disabled, probe recusa -ENODEV nomeando sensor/PHY/clocks/
    supplies faltantes. HW=0, NAO-FLASHABLE."""
    inject_kconfig(
        root, tree,
        "drivers/media/platform/mediatek/mt6899-rodin-camera/Kconfig",
        "drivers/media/platform/mediatek/Kconfig",
        "VIDEO_MT6899_RODIN_CAMERA", terminator=None)
    mk = tree / "drivers/media/platform/mediatek/Makefile"
    if not mk.is_file():
        sys.exit("FAIL Makefile: mediatek/Makefile ausente na "
                 "pinada (camera compile-only)")
    # descida obj-y: objeto segue gated no Makefile do subdir;
    # obj-$(CONFIG) no pai nao desce com simbolo off e o alvo
    # .o explicito do mini-build fica sem regra (compile-only)
    line = "obj-y += mt6899-rodin-camera/"
    if line not in mk.read_text().splitlines():
        mk.write_text(mk.read_text().rstrip() + "\n" + line + "\n")
    sub = (tree / "drivers/media/platform/mediatek/"
           "mt6899-rodin-camera/Makefile")
    if not sub.is_file() or \
            "rodin_camera.o" not in sub.read_text():
        sys.exit("FAIL Makefile: camera/Makefile sem objeto "
                 "(overlay nao copiou o skeleton)")


def main(argv):
    if len(argv) != 3:
        sys.exit("uso: inject_mt6899_overlay.py ROOT TREE")
    root, tree = pathlib.Path(argv[1]), pathlib.Path(argv[2])
    inject_kconfig(root, tree, "drivers/clk/mediatek/Kconfig.mt6899",
                   "drivers/clk/mediatek/Kconfig", "COMMON_CLK_MT6899")
    inject_kconfig(root, tree, "drivers/pinctrl/mediatek/Kconfig.mt6899",
                   "drivers/pinctrl/mediatek/Kconfig", "PINCTRL_MT6899")
    inject_kconfig_before_endmenu(root, tree,
                                  "drivers/mfd/Kconfig.mt6375-rodin",
                                  "drivers/mfd/Kconfig",
                                  "MFD_MT6375_RODIN")
    inject_makefile(root, tree, "drivers/clk/mediatek/Makefile.mt6899",
                    "drivers/clk/mediatek/Makefile")
    inject_makefile(root, tree, "drivers/pinctrl/mediatek/Makefile.mt6899",
                    "drivers/pinctrl/mediatek/Makefile")
    # Touch spi1 CS0 dual-source: sem isto o FT3683G local nunca
    # entra no Kconfig/Makefile da pinada e o mini-build verde nao
    # compila nenhum driver de touch (no DTS segue disabled).
    inject_kconfig(root, tree,
                   "drivers/input/touchscreen/Kconfig.ft3683g",
                   "drivers/input/touchscreen/Kconfig",
                   "TOUCHSCREEN_FOCALTECH_FT3683G", terminator="endif")
    inject_makefile(root, tree,
                    "drivers/input/touchscreen/Makefile.ft3683g",
                    "drivers/input/touchscreen/Makefile")
    # GT9916R skeleton: sem isto o .c local nunca entrava na
    # pinada (so LATENT textual + host test do header) e erro
    # de compilacao do driver passava verde. Simbolo segue
    # off (pin not-set), no disabled, probe -ENODEV; o objeto
    # explicito do mini-build e a prova, compilar != ligar.
    inject_kconfig(root, tree,
                   "drivers/input/touchscreen/Kconfig.gt9916r",
                   "drivers/input/touchscreen/Kconfig",
                   "TOUCHSCREEN_GOODIX_GT9916R", terminator="endif")
    inject_makefile(root, tree,
                    "drivers/input/touchscreen/Makefile.gt9916r",
                    "drivers/input/touchscreen/Makefile")
    print("overlay clk/pinctrl/touch MT6899 OK")
    # DSI skeleton: injeta p/ o mini-build provar compilacao do
    # objeto e o pin not-set do defconfig resolver. Simbolo segue
    # off e o no DTS disabled; nada aqui liga display.
    inject_kconfig(root, tree,
                   "drivers/gpu/drm/mediatek/Kconfig.mt6899-dsi",
                   "drivers/gpu/drm/mediatek/Kconfig",
                   "DRM_MEDIATEK_DSI_MT6899", terminator=None)
    inject_makefile(root, tree,
                    "drivers/gpu/drm/mediatek/Makefile.mt6899-dsi",
                    "drivers/gpu/drm/mediatek/Makefile")
    print("overlay clk/pinctrl/dsi MT6899 OK")
    # DSC skeleton (lane11): mesmo tratamento do DSI -- sem
    # inject, o fragmento Kconfig/Makefile do DSC nunca entrava
    # na pinada e o objeto nem compilava no mini-build. Simbolo
    # segue off (pin not-set no defconfig), no DTS disabled,
    # probe recusa -ENODEV; nada aqui liga display.
    inject_kconfig(root, tree,
                   "drivers/gpu/drm/mediatek/Kconfig.mt6899-disp-dsc",
                   "drivers/gpu/drm/mediatek/Kconfig",
                   "DRM_MEDIATEK_DISP_DSC_MT6899", terminator=None)
    inject_makefile(root, tree,
                    "drivers/gpu/drm/mediatek/Makefile.mt6899-disp-dsc",
                    "drivers/gpu/drm/mediatek/Makefile")
    print("overlay disp-dsc MT6899 OK")
    # PHY MIPI D-PHY: sem isto o fragmento Kconfig/Makefile da lane
    # PHY nunca entrava na arvore pinada e o simbolo do fragmento
    # display-touch era descartado em silencio. Simbolo segue OFF
    # (pin no rodin_defconfig, nos DTS disabled, probe -ENODEV).
    inject_kconfig(root, tree,
                   "drivers/phy/mediatek/Kconfig.mt6899-mipi-dphy",
                   "drivers/phy/mediatek/Kconfig",
                   "PHY_MTK_MIPI_DPHY_MT6899", terminator=None)
    inject_makefile(root, tree,
                    "drivers/phy/mediatek/Makefile.mt6899-mipi-dphy",
                    "drivers/phy/mediatek/Makefile")
    print("overlay clk/pinctrl/phy-mipi-dphy MT6899 OK")
    # PHY xsphy MT6899 compile-only: mesmo orfao do MIPI D-PHY --
    # sem inject, Kconfig/Makefile.mt6899-xsphy nunca entravam na
    # pinada, PHY_MTK_XSPHY_MT6899 nao existia e
    # phy-mtk-xsphy-mt6899.c nunca compilava (so checker textual).
    # Simbolo segue OFF (pin not-set defconfig/seed/fragmento,
    # no u3phy disabled, probe -ENODEV); upstream PHY_MTK_XSPHY=y
    # e outro driver, nada aqui liga USB/Type-C. HW=0.
    inject_kconfig(root, tree,
                   "drivers/phy/mediatek/Kconfig.mt6899-xsphy",
                   "drivers/phy/mediatek/Kconfig",
                   "PHY_MTK_XSPHY_MT6899", terminator=None)
    inject_makefile(root, tree,
                    "drivers/phy/mediatek/Makefile.mt6899-xsphy",
                    "drivers/phy/mediatek/Makefile")
    print("overlay phy-xsphy-mt6899 MT6899 OK (off, compile-only)")
    inject_kconfig(root, tree, "drivers/leds/Kconfig.aw21024",
                   "drivers/leds/Kconfig", "LEDS_AW21024",
                   terminator=None)
    inject_makefile(root, tree, "drivers/leds/Makefile.aw21024",
                    "drivers/leds/Makefile")
    print("overlay clk/pinctrl MT6899 + leds AW21024 OK")
    # Thermal LVTS fail-closed: sem injetar, o simbolo nao existe na
    # arvore pinada, o pin "not set" do defconfig passa por ausencia
    # e mt6899-lvts.c nunca compila nem passa checkpatch (codigo morto
    # fingindo claim do compatible). Injetar nao liga nada: simbolo
    # segue "not set", no DTS disabled, zero cooling-maps.
    inject_kconfig(root, tree, "drivers/thermal/Kconfig.mt6899-lvts",
                   "drivers/thermal/Kconfig", "MTK_MT6899_LVTS_THERMAL",
                   terminator="endif")
    inject_makefile(root, tree, "drivers/thermal/Makefile.mt6899-lvts",
                    "drivers/thermal/Makefile")
    print("overlay clk/pinctrl/thermal-lvts MT6899 OK")
    # SCP/sensorhub: fragmento injetado p/ o simbolo existir e o
    # pin "not set" do defconfig ser conferivel; sem isto o =m do
    # fragmento antigo era simbolo morto e o .c nunca compilava.
    inject_kconfig(root, tree, "drivers/remoteproc/Kconfig.mt6899-scp",
                   "drivers/remoteproc/Kconfig", "MTK_SCP_MT6899")
    inject_makefile(root, tree, "drivers/remoteproc/Makefile.mt6899-scp",
                    "drivers/remoteproc/Makefile")
    print("overlay clk/pinctrl/scp MT6899 OK")
    inject_makefile(root, tree, "drivers/mfd/Makefile.mt6375-rodin",
                    "drivers/mfd/Makefile")
    # MT6363 SPMI/regulator skeleton: sem injetar, o simbolo nao
    # existe na pinada e o .c nunca compila; segue off/disabled.
    inject_kconfig_before_endmenu(root, tree,
                                  "drivers/mfd/Kconfig.mt6363-rodin",
                                  "drivers/mfd/Kconfig",
                                  "MFD_MT6363_RODIN")
    inject_makefile(root, tree, "drivers/mfd/Makefile.mt6363-rodin",
                    "drivers/mfd/Makefile")
    print("overlay clk/pinctrl/mt6375 MT6899 OK")
    # Charger MT6363 + sensores IIO rodin compile-only (lane10
    # noite-0621): sem injetar, simbolo morto, pin "not set" passa
    # por ausencia e o .c nunca compila. Append EOF
    # (terminator=None): drivers/power/supply/Kconfig e
    # drivers/iio/Kconfig fecham com "endif # ..." e o terminator
    # nao casa; fora do menu/if, depends segura o simbolo off.
    # Zero flip: CHARGER_MT6363_RODIN/RODIN_MT6899_SENSORS/IIO
    # seguem not set, nos DTS disabled, HW=0.
    inject_kconfig(root, tree,
                   "drivers/power/supply/Kconfig.mt6363-charger-rodin",
                   "drivers/power/supply/Kconfig",
                   "CHARGER_MT6363_RODIN", terminator=None)
    inject_makefile(root, tree,
                    "drivers/power/supply/Makefile.mt6363-charger-rodin",
                    "drivers/power/supply/Makefile")
    inject_kconfig(root, tree, "drivers/iio/sensors/Kconfig.fragment",
                   "drivers/iio/Kconfig", "RODIN_MT6899_SENSORS",
                   terminator=None)
    inject_makefile(root, tree, "drivers/iio/sensors/Makefile.fragment",
                    "drivers/iio/Makefile")
    print("overlay charger-mt6363/sensores-iio compile-only OK")
    # NFC/fingerprint compile-only: sem injetar, os simbolos
    # nao existem na pinada, os pins not-set do defconfig
    # passam por ausencia e os .c nunca compilam (fingerprint
    # nem latente era). Injetar nao liga nada: simbolos off,
    # nos DTS disabled, probe -ENODEV, eSE nunca alvo.
    inject_kconfig(root, tree,
                   "drivers/nfc/Kconfig.mt6899-nfc",
                   "drivers/nfc/Kconfig", "NFC_MT6899_RODIN")
    inject_makefile(root, tree,
                    "drivers/nfc/Makefile.mt6899-nfc",
                    "drivers/nfc/Makefile")
    inject_kconfig(root, tree,
                   "drivers/input/Kconfig.rodin-fingerprint",
                   "drivers/input/Kconfig",
                   "INPUT_RODIN_FINGERPRINT")
    inject_makefile(root, tree,
                    "drivers/input/Makefile.rodin-fingerprint",
                    "drivers/input/Makefile")
    print("overlay clk/pinctrl/nfc-fingerprint MT6899 OK")
    # CCCI modem skeleton sidecar (noite-0621/04): sem injetar, o
    # simbolo nao existe na pinada, o pin do fragmento skeleton e
    # descartado em silencio e o .c nunca compila. Injetar nao
    # liga nada: simbolo off (so fragmento skeleton, fora do
    # defconfig), nos DTS disabled, probe -ENODEV, HW=0.
    # Pai mediatek/ ausente na pinada: criar Kconfig/Makefile e
    # ligar em drivers/misc (idempotente), senao FileNotFound
    # (ci-build d002863) ou simbolo invisivel sem descida.
    ensure_mediatek_misc_parent(tree)
    inject_kconfig_before_endmenu(
        root, tree, "drivers/misc/mediatek/ccci/Kconfig.mt6899-ccci",
        "drivers/misc/mediatek/Kconfig", "MTK_CCCI_MT6899")
    # Descida p/ ccci/: Makefile do subdir ja copiado pelo
    # mini-build a partir do fragmento; obj-y so desce, quem
    # decide compilar e o obj-$(CONFIG_MTK_CCCI_MT6899) de la.
    ccci_mk = tree / "drivers/misc/mediatek/ccci/Makefile"
    if not ccci_mk.is_file() or "obj-$(CONFIG_MTK_CCCI_MT6899)" \
            not in ccci_mk.read_text():
        sys.exit("FAIL Makefile: ccci/Makefile sem obj- CCCI "
                 "(overlay nao copiou o fragmento)")
    mtk_mk = tree / "drivers/misc/mediatek/Makefile"
    if "obj-y += ccci/" not in mtk_mk.read_text().splitlines():
        mtk_mk.write_text(mtk_mk.read_text().rstrip()
                          + "\nobj-y += ccci/\n")
    print("overlay clk/pinctrl/ccci-skeleton MT6899 OK")
    # Suspend skeleton compile-only: sem injetar, o simbolo nao
    # existe na pinada, o pin not-set passa por ausencia e o .c
    # nunca compila. Injetar nao liga nada: simbolo off, no DTS
    # disabled (binding const), probe -EOPNOTSUPP, HW=0. Pai
    # mediatek/ ja criado acima p/ o CCCI.
    inject_kconfig_before_endmenu(
        root, tree,
        "drivers/misc/mediatek/suspend/Kconfig.mt6899-suspend",
        "drivers/misc/mediatek/Kconfig",
        "MTK_MT6899_SUSPEND_RODIN")
    susp_mk = tree / "drivers/misc/mediatek/suspend/Makefile"
    if not susp_mk.is_file() or \
            "obj-$(CONFIG_MTK_MT6899_SUSPEND_RODIN)" \
            not in susp_mk.read_text():
        sys.exit("FAIL Makefile: suspend/Makefile sem obj- "
                 "suspend (overlay nao copiou o fragmento)")
    if "obj-y += suspend/" not in mtk_mk.read_text().splitlines():
        mtk_mk.write_text(mtk_mk.read_text().rstrip()
                          + "\nobj-y += suspend/\n")
    print("overlay suspend-skeleton MT6899 OK (off, compile-only)")
    # Audio afe/codec/amp compile-only: descida em sound/ com
    # SOUND off; simbolos seguem off, zero playback (HW=0).
    inject_audio_compile_only(tree)
    print("overlay audio compile-only MT6899 OK")
    # GPU skeleton rodin_mt6899_gpu: sem injetar, o simbolo nao
    # existe na pinada, o pin not-set do defconfig passa por
    # ausencia e o .c nunca compila (claim sem objeto). Injetar
    # nao liga nada: simbolo segue not-set exato no .config, no
    # gpu disabled, probe recusa -ENODEV/-EOPNOTSUPP, Panthor=m
    # e Panfrost/Lima off (G720 Valhall CSF, nunca JM/Utgard).
    inject_kconfig(root, tree,
                   "drivers/gpu/rodin-mt6899-gpu/Kconfig",
                   "drivers/gpu/Kconfig",
                   "RODIN_MT6899_GPU", terminator=None)
    inject_makefile(root, tree,
                    "drivers/gpu/Makefile.rodin-mt6899-gpu",
                    "drivers/gpu/Makefile")
    print("overlay gpu skeleton rodin-mt6899 OK (off, compile-only)")
    # IOMMU/SMI skeleton: sem injetar, o simbolo nao existe na
    # pinada, o pin "not set" passa por ausencia e o .c nunca
    # compila. Append EOF (fora do if IOMMU_SUPPORT, depends so
    # OF, sem select): injetar nao liga core/SMI nem consumidor.
    inject_kconfig(root, tree,
                   "drivers/iommu/Kconfig.mt6899-iommu-smi",
                   "drivers/iommu/Kconfig",
                   "MTK_MT6899_IOMMU_SMI", terminator=None)
    inject_makefile(root, tree,
                    "drivers/iommu/Makefile.mt6899-iommu-smi",
                    "drivers/iommu/Makefile")
    print("overlay iommu-smi MT6899 OK")
    # UFS+USB skeletons compile-only (lane05 noite-1035): sem
    # injetar, SCSI_UFS_MT6899_GATE/RODIN_MT6899_USB nao existem
    # na pinada, os pins not-set do defconfig passam por
    # ausencia e os .c nunca compilam (claim sem objeto).
    # Append EOF (terminator=None, depends OF[/COMPILE_TEST],
    # sem select): injetar nao liga UFS/MTU3/xhci, nos DTS
    # disabled, probe -ENODEV, zero escrita UFS, HW=0.
    inject_kconfig(root, tree,
                   "drivers/ufs/host/Kconfig.ufs-mt6899",
                   "drivers/ufs/host/Kconfig",
                   "SCSI_UFS_MT6899_GATE", terminator=None)
    inject_makefile(root, tree,
                    "drivers/ufs/host/Makefile.ufs-mt6899",
                    "drivers/ufs/host/Makefile")
    inject_kconfig(root, tree, "drivers/usb/host/Kconfig",
                   "drivers/usb/host/Kconfig",
                   "RODIN_MT6899_USB", terminator=None)
    inject_makefile(root, tree, "drivers/usb/host/Makefile",
                    "drivers/usb/host/Makefile")
    print("overlay ufs-usb skeletons MT6899 OK (off, compile-only)")
    # Wifi-bt skeleton compile-only (lane19): simbolo fora do
    # if WLAN_VENDOR_MEDIATEK (vendor/CFG80211/BT off) p/ resolver
    # not-set exato, e descida obj-y net->wireless->mediatek->
    # mt6899-wifi-bt so p/ o alvo .o explicito existir; o obj-
    # gated do subdir segue off, nada linka nem vira .ko, nos
    # disabled, guard firmware/WMT recusa bind. HW=0.
    inject_kconfig(
        root, tree,
        "drivers/net/wireless/mediatek/mt6899-wifi-bt/Kconfig",
        "drivers/net/wireless/mediatek/Kconfig",
        "MTK_WIFI_BT_MT6899", terminator=None)
    for mk_rel, line in (
            ("drivers/net/Makefile", "obj-y += wireless/"),
            ("drivers/net/wireless/Makefile", "obj-y += mediatek/"),
            ("drivers/net/wireless/mediatek/Makefile",
             "obj-y += mt6899-wifi-bt/")):
        mk = tree / mk_rel
        if not mk.is_file():
            sys.exit(f"FAIL wifi-bt: {mk_rel} ausente na pinada")
        if line not in mk.read_text().splitlines():
            mk.write_text(mk.read_text().rstrip() + "\n" + line + "\n")
    # Lane9: 2o esqueleto wifi-bt (rodin/) era orfao declarado
    # compile-only sem Kconfig/Makefile/inject: nunca compilava.
    # Simbolo fora do if WLAN_VENDOR_MEDIATEK (idem acima) p/
    # resolver not-set exato; descida obj-y so p/ o alvo .o
    # explicito, obj- gated off, nada linka nem vira .ko. HW=0.
    inject_kconfig(
        root, tree,
        "drivers/net/wireless/mediatek/rodin/Kconfig",
        "drivers/net/wireless/mediatek/Kconfig",
        "RODIN_CONNSYS_WIFI_BT", terminator=None)
    mk = tree / "drivers/net/wireless/mediatek/Makefile"
    if "obj-y += rodin/" not in mk.read_text().splitlines():
        mk.write_text(mk.read_text().rstrip() + "\nobj-y += rodin/\n")
    print("overlay wifi-bt skeleton MT6899 OK (off, compile-only)")
    # GPS/connsys compile-only (lanes-2105/03): sem injetar, os
    # simbolos nao existem na pinada, os pins not-set do
    # defconfig passam por ausencia e os .c nunca compilam
    # (so LATENT). connectivity/ usa o pai mediatek/ do CCCI
    # (ensure acima); gnss/ existe upstream mas a descida e
    # obj-$(CONFIG_GNSS) com GNSS off, entao obj-y so desce e
    # quem decide e o obj-$(CONFIG_RODIN_CONNSYS_NMEA).
    # Injetar nao liga nada: simbolos off, consys disabled,
    # probe -EOPNOTSUPP, parser puro. HW=0, NAO-FLASHABLE.
    ensure_mediatek_misc_parent(tree)
    inject_kconfig_before_endmenu(
        root, tree,
        "drivers/misc/mediatek/connectivity/Kconfig.mt6899-connsys",
        "drivers/misc/mediatek/Kconfig", "MTK_CONNSYS_MT6899")
    conn_mk = tree / "drivers/misc/mediatek/connectivity/Makefile"
    if not conn_mk.is_file() or \
            "obj-$(CONFIG_MTK_CONNSYS_MT6899)" \
            not in conn_mk.read_text():
        sys.exit("FAIL Makefile: connectivity/Makefile sem obj- "
                 "connsys (overlay nao copiou o fragmento)")
    mtk_mk = tree / "drivers/misc/mediatek/Makefile"
    if "obj-y += connectivity/" not in \
            mtk_mk.read_text().splitlines():
        mtk_mk.write_text(mtk_mk.read_text().rstrip()
                          + "\nobj-y += connectivity/\n")
    inject_kconfig(root, tree,
                   "drivers/gnss/Kconfig.rodin-connsys-nmea",
                   "drivers/gnss/Kconfig", "RODIN_CONNSYS_NMEA",
                   terminator=None)
    inject_makefile(root, tree,
                    "drivers/gnss/Makefile.rodin-connsys-nmea",
                    "drivers/gnss/Makefile")
    drv_mk = tree / "drivers/Makefile"
    if not drv_mk.is_file():
        sys.exit("FAIL gps-connsys: drivers/Makefile ausente "
                 "na pinada")
    if "obj-y += gnss/" not in drv_mk.read_text().splitlines():
        drv_mk.write_text(drv_mk.read_text().rstrip()
                          + "\nobj-y += gnss/\n")
    print("overlay gps-connsys compile-only MT6899 OK "
          "(off, compile-only)")
    # Wiring lote B compile-only (B1-05 wdt, B2-04 sensorhub,
    # B2-06 bateria off, B2-08 gps gate): sem injetar, os
    # simbolos nao existem na pinada, pins not-set passam por
    # ausencia e os .c nunca compilam. Append EOF
    # (terminator=None: Kconfig pai fecha em endif/endmenu e
    # esconderia o simbolo com o core off). Injetar nao liga
    # nada: simbolos off, nos disabled, probe recusa. HW=0.
    inject_kconfig(root, tree,
                   "drivers/watchdog/Kconfig.mt6899-wdt",
                   "drivers/watchdog/Kconfig",
                   "WDT_MT6899_RODIN", terminator=None)
    inject_makefile(root, tree,
                    "drivers/watchdog/Makefile.mt6899-wdt",
                    "drivers/watchdog/Makefile")
    inject_kconfig(root, tree,
                   "drivers/iio/sensors/Kconfig.sensorhub",
                   "drivers/iio/Kconfig",
                   "RODIN_MT6899_SENSORHUB", terminator=None)
    inject_makefile(root, tree,
                    "drivers/iio/sensors/Makefile.sensorhub",
                    "drivers/iio/Makefile")
    inject_kconfig(
        root, tree,
        "drivers/power/supply/Kconfig.rodin-battery-diag",
        "drivers/power/supply/Kconfig",
        "BATTERY_RODIN_DIAG", terminator=None)
    inject_makefile(
        root, tree,
        "drivers/power/supply/Makefile.rodin-battery-diag",
        "drivers/power/supply/Makefile")
    inject_kconfig(root, tree,
                   "drivers/gnss/Kconfig.rodin-gps-gate",
                   "drivers/gnss/Kconfig", "RODIN_GPS_GATE",
                   terminator=None)
    inject_makefile(root, tree,
                    "drivers/gnss/Makefile.rodin-gps-gate",
                    "drivers/gnss/Makefile")
    # Lane9: esqueleto GNSS (rodin_gnss.c) idem orfao: fonte
    # declarada compile-only sem fragmento/inject, nunca
    # compilava. Simbolo off, GNSS off, probe -ENODEV. HW=0.
    inject_kconfig(root, tree,
                   "drivers/gnss/Kconfig.rodin-gnss",
                   "drivers/gnss/Kconfig", "RODIN_GNSS",
                   terminator=None)
    inject_makefile(root, tree,
                    "drivers/gnss/Makefile.rodin-gnss",
                    "drivers/gnss/Makefile")
    print("overlay wiring lote B wdt/sensorhub/bateria/gps "
          "OK (off, compile-only)")
    # Camera skeleton compile-only (lane18, ver funcao acima).
    inject_camera_compile_only(root, tree)
    print("overlay camera skeleton MT6899 OK (off, compile-only)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
