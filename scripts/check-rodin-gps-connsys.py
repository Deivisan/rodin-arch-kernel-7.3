#!/usr/bin/env python3
# Fail-closed: fatia GPS do connsys MT6899 (rodin, Linux 7.3).
#
# NAO-FLASHABLE, HW=0. GPS nao tem no/reg/IRQ proprios nesta arvore:
# vive dentro do combo consys (Wi-Fi/BT/GPS) e a unica descricao
# gps-especifica e a fatia RO de EMI (ro-gps-emi-size). Config GNSS
# (drivers/gnss serial) existe, mas e estrangeira a esse caminho e
# fica pinada off nos 3 espelhos (lane1927/1909).
# Este checker prova exatamente isso, sem inventar no de GPS:
#   - ro-gps-emi-size do dtsi == .ro_gps_size do driver-data == 0xa0000,
#     > 0, e ro-bt + ro-gps + ro-wifi == ro-emi-size (soma fecha com a
#     fatia GPS dentro, nao ao lado);
#   - layout EMI inteiro fecha dtsi == driver-data (emi-size, ro/rw,
#     emi-alignment, emi-max-addr, ppb-emi-offset), alignment e
#     potencia de dois, emi-size e multiplo do alignment e >= a fatia
#     GPS, e ro + rw + alignment == emi-size (guard de cauda);
#   - a prop DT "ro-gps-emi-size" esta mapeada p/ ro_gps_size na tabela
#     de validacao do driver (drift dtsi<->C e rejeitado);
#   - nenhum no/compatible/firmware-name de GPS descrito (gps@,
#     mediatek,gps, firmware-name) e consys segue status="disabled"
#     no dtsi e re-pinado em mt6899-rodin.dts (&consys disabled);
#   - combo que carrega o GPS pinado off: MTK_COMBO e
#     MTK_COMBO_CHIP_CONSYS_6899 "is not set" no fragmento connsys;
#   - GNSS e GNSS_MTK_SERIAL pinados off no fragmento E no
#     rodin_defconfig (fonte que o mini-build compila);
#   - GNSS estrangeiro pinado off: GNSS e GNSS_MTK_SERIAL "is not
#     set" exatamente 1x em cada espelho (defconfig, seed-off,
#     fragmento connsys) e nenhum CONFIG_GNSS(_*) =[ym] neles
#     (generico: GNSS_UBX_SERIAL e futuros tambem caem);
#   - combo_name declara GPS e o probe segue recusando (-EOPNOTSUPP),
#     sem request_firmware/ioremap/regulator/clk prepare-enable;
#   - build compile-only (lanes-2105/03): os dois .o em OBJECTS
#     do mini-build exatamente 1x, cp das fontes, inject dos
#     simbolos/descidas, pins not-set no defconfig e negativo
#     System.map/.ko pos-Image -- sem isto gps-connsys:build
#     volta a latente (fonte conferida, nada compilado).
# Qualquer flip/descricao nova de GPS sem provider/firmware medidos
# quebra aqui antes de virar credito de placar.
#
# Usage: check-rodin-gps-connsys.py [tree-root]
# Exit 0 = PASS, 1 = FAIL com motivos.
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
DRIVER_C = "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c"
FRAG = "arch/arm64/configs/rodin-73-connsys.config"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED = "arch/arm64/configs/seed-off.config"
ESPELHOS = (FRAG, DEFCONFIG, SEED)
GNSS_PINS = ("GNSS", "GNSS_MTK_SERIAL")
MINI = "scripts/ci/mini-build.sh"
INJECT = "scripts/ci/inject_mt6899_overlay.py"
BUILD_OBJS = ("drivers/misc/mediatek/connectivity/"
              "mtk-connsys-mt6899.o",
              "drivers/gnss/rodin-connsys-nmea.o")
# linha exata do loop de cp (LATENT tambem cita os .c, entao
# substring simples seria vacua p/ provar a copia)
BUILD_SRCS = ("for f in drivers/misc/mediatek/connectivity/"
              "mtk-connsys-mt6899.c \\\n",
              "for f in drivers/gnss/rodin-connsys-nmea.c \\\n")
BUILD_SYMS = ("MTK_CONNSYS_MT6899", "RODIN_CONNSYS_NMEA")
# Familia ancorada: GNSS e GNSS_*; GNSSX (outro simbolo) nao casa.
GNSS_ON = re.compile(r"^CONFIG_GNSS(?:_[A-Z0-9_]+)?=[ym](?:\s|$)", re.M)
GPS_RO = 0x0A0000
BANNED_CALLS = ("request_firmware(", "ioremap(", "regulator_enable(",
                "clk_prepare_enable(")


def check_texts(txt):
    """txt: {rel: conteudo} -> lista de erros (vazia = PASS)."""
    errs = [f"missing file {rel}"
            for rel in (DTSI, RODIN, DRIVER_C, MINI, INJECT)
            + ESPELHOS if rel not in txt]
    if errs:
        return errs
    dtsi, rodin, c_src, frag = txt[DTSI], txt[RODIN], txt[DRIVER_C], txt[FRAG]

    def dts_u32(prop):
        m = re.search(rf"{re.escape(prop)} = <(0x[0-9a-f]+)>", dtsi)
        return int(m.group(1), 16) if m else None

    def c_field(field):
        m = re.search(rf"\.{field} = (0x[0-9a-f]+)", c_src)
        return int(m.group(1), 16) if m else None

    gps_dts, gps_c = dts_u32("ro-gps-emi-size"), c_field("ro_gps_size")
    if gps_dts != GPS_RO:
        errs.append(f"ro-gps-emi-size dtsi={gps_dts!r} != 0xa0000")
    if gps_c != GPS_RO:
        errs.append(f".ro_gps_size C={gps_c!r} != 0xa0000")
    parts = [dts_u32(p) for p in
             ("ro-bt-emi-size", "ro-gps-emi-size", "ro-wifi-emi-size")]
    if None in parts or sum(parts) != dts_u32("ro-emi-size"):
        errs.append(f"ro parts {parts} nao somam ro-emi-size")
    # Layout EMI inteiro: sem isto, emi-alignment/emi-size/rw podiam
    # derivar no dtsi e o checker seguia verde (o probe pegaria no
    # boot, tarde demais p/ gate offline). Fail-closed aqui.
    emi_props = (("emi-size", "emi_size"), ("ro-emi-size", "ro_size"),
                 ("rw-emi-size", "rw_size"),
                 ("emi-alignment", "alignment"),
                 ("emi-max-addr", "max_addr"),
                 ("ppb-emi-offset", "ppb_offset"))
    emi = {}
    for prop, field in emi_props:
        emi[field] = dts_u32(prop)
        if emi[field] is None or emi[field] != c_field(field):
            errs.append(f"{prop} dtsi={emi[field]!r} != "
                        f".{field} C={c_field(field)!r}")
    align, total = emi["alignment"], emi["emi_size"]
    if not align or align & (align - 1):
        errs.append(f"emi-alignment {align!r} nao e potencia de dois")
    elif not total or total % align:
        errs.append(f"emi-size {total!r} nao e multiplo do alignment")
    if not total or not gps_dts or total < gps_dts:
        errs.append(f"emi-size {total!r} menor que ro-gps-emi-size")
    if None not in (emi["ro_size"], emi["rw_size"], align, total) and \
            emi["ro_size"] + emi["rw_size"] + align != total:
        errs.append("ro+rw+alignment nao fecha emi-size")
    if '"ro-gps-emi-size"' not in c_src or "ro_gps_size) }" not in \
            c_src.split('"ro-gps-emi-size"', 1)[-1][:80]:
        errs.append("prop ro-gps-emi-size sem mapeamento p/ ro_gps_size")
    if '"MT6899(BT/WIFI/GPS combo)"' not in c_src:
        errs.append("combo_name sem GPS")
    # GPS nao descrito como no proprio (nao inventar hardware)
    for needle in ("gps@", "mediatek,gps", "firmware-name"):
        if needle in dtsi:
            errs.append(f"{needle} descrito no dtsi sem provider/firmware")
    consys = dtsi.split("consys: consys@18000000 {", 1)[-1]
    if 'status = "disabled";' not in consys.split("wifi:", 1)[0]:
        errs.append("consys nao disabled no dtsi")
    # Override duplicado/tardio: re.search so via o 1o &consys e
    # &wifi/&bt/&connfem nem eram olhados -- um 2o bloco no fim do
    # rodin.dts (dtc: ultimo vence) ou no dtsi ligava o combo com
    # PASS. Agora: TODOS os corpos &label (chaves balanceadas,
    # comentarios fora) dos 4 nos do combo sao varridos; &consys
    # tem que existir e todo corpo dele ser disabled, e nenhum
    # corpo pode ter status okay/ok ("ok" e sinonimo DT).
    def strip_comments(t):
        return re.sub(r"//.*", "", re.sub(r"/\*.*?\*/", "", t,
                                           flags=re.S))
    def label_bodies(code, label):
        bodies = []
        for m in re.finditer(rf"&{label}\b\s*\{{", code):
            depth, i = 1, m.end()
            while i < len(code) and depth:
                if code[i] == "{":
                    depth += 1
                elif code[i] == "}":
                    depth -= 1
                i += 1
            bodies.append(code[m.end():i - 1] if depth == 0
                          else code[m.end():])
        return bodies
    status_on = re.compile(r'status\s*=\s*"(?:okay|ok)"')
    if status_on.search(strip_comments(dtsi)):
        errs.append('status okay/ok no dtsi connsys (flip do combo)')
    rodin_code = strip_comments(rodin)
    consys_bodies = label_bodies(rodin_code, "consys")
    if not consys_bodies or any(
            'status = "disabled";' not in b for b in consys_bodies):
        errs.append("&consys override disabled ausente/nao-unico "
                    "em rodin.dts")
    for label in ("consys", "wifi", "bt", "connfem"):
        for b in label_bodies(rodin_code, label):
            if status_on.search(b):
                errs.append(f"&{label} status okay/ok em rodin.dts "
                            "(override tardio liga o combo)")
    for sym in ("MTK_COMBO", "MTK_COMBO_CHIP_CONSYS_6899"):
        if f"# CONFIG_{sym} is not set" not in frag:
            errs.append(f"CONFIG_{sym} nao pinado off")
        if re.search(rf"^CONFIG_{sym}=[ym]", frag, re.M):
            errs.append(f"CONFIG_{sym} habilitado")
    # GNSS/GNSS_MTK_SERIAL: pin off no fragmento E no defconfig real
    # (o mini-build compila o defconfig, nao o fragmento; =y/=m la
    # compilava driver GNSS sem no DTS nem provider connsys).
    for sym in ("GNSS", "GNSS_MTK_SERIAL"):
        for rel, body in ((FRAG, frag), (DEFCONFIG, txt[DEFCONFIG])):
            if f"# CONFIG_{sym} is not set" not in body:
                errs.append(f"CONFIG_{sym} nao pinado off em {rel}")
            if re.search(rf"^CONFIG_{sym}=[ym]", body, re.M):
                errs.append(f"CONFIG_{sym} habilitado em {rel}")
    # GNSS serial estrangeiro: pin linha-exata 1x por espelho (anti
    # substring/duplicado) + flip generico da familia nos 3.
    for rel in ESPELHOS:
        lines = txt[rel].splitlines()
        for sym in GNSS_PINS:
            pin = f"# CONFIG_{sym} is not set"
            if lines.count(pin) != 1:
                errs.append(f"{pin} x{lines.count(pin)} em {rel} (!=1)")
        for m in GNSS_ON.finditer(txt[rel]):
            errs.append(f"GNSS estrangeiro habilitado em {rel}: "
                        f"{m.group(0).strip()}")
    # Build compile-only: objeto fora de OBJECTS/cp/inject ou
    # sem negativo pos-Image = celula build volta a parcial.
    mini, inject = txt[MINI], txt[INJECT]
    for obj in BUILD_OBJS:
        if mini.count("\t" + obj + "\n") != 1:
            errs.append(f"mini-build: {obj} ausente/duplicado "
                        "em OBJECTS (build latente)")
    for src in BUILD_SRCS:
        if src not in mini:
            errs.append(f"mini-build: overlay nao copia {src}")
    for sym in BUILD_SYMS:
        pin = f"# CONFIG_{sym} is not set"
        if txt[DEFCONFIG].splitlines().count(pin) != 1 or \
                re.search(rf"^CONFIG_{sym}=[ym]",
                          txt[DEFCONFIG], re.M):
            errs.append(f"defconfig: {pin} exatamente 1x "
                        "(compile-only, simbolo off)")
        if f'"{sym}"' not in inject:
            errs.append(f"inject: simbolo {sym} nao injetado")
    for line in ("obj-y += connectivity/", "obj-y += gnss/"):
        if line not in inject:
            errs.append(f"inject: descida compile-only "
                        f"ausente: {line}")
    # Guarda ancorada em codigo executavel: needle so em
    # comentario/echo nao prova negativo pos-Image nenhum.
    code = "\n".join(ln for ln in mini.splitlines()
                      if not ln.lstrip().startswith("#"))
    for pat, nome in (
            (r"for sym in mtk_connsys_mt6899_probe "
             r"rodin_nmea_parse\b", "loop System.map gps"),
            (r"rodin_nmea_parse \\\n\s+rodin_connsys_ownership_check; do",
             "loop ownership gps"),
            (r'grep -q " \$sym\\\$" "\$OUT/System\.map"',
             "grep System.map gps"),
            (r"for ko in mtk-connsys-mt6899\.ko "
             r"rodin-connsys-nmea\.ko\b", "loop .ko gps"),
            (r'find "\$OUT" -name "\$ko"', "find .ko gps")):
        if not re.search(pat, code):
            errs.append(f"mini-build: negativo pos-Image "
                        f"ausente/fora de codigo: {nome}")
    # Fora da LATENT + fail-closed estrito + assert do objeto:
    # voltar p/ LATENT, perder o grep not-set exato do .config
    # ou o test -s/readelf do loop OBJECTS reabre o fail-open
    # (pin por ausencia / objeto nao conferido) sem quebrar
    # nenhum needle acima.
    for sym in BUILD_SYMS:
        if f'"{sym}|' in mini:
            errs.append(f"mini-build: {sym} voltou p/ LATENT "
                        "(compile-only nao e latente)")
        if f"# CONFIG_{sym} is not set" not in mini:
            errs.append(f"mini-build: strict not-set de {sym} "
                        "ausente (simbolo off nao fail-closed)")
    for needle in ('test -s "$OUT/$obj"',
                   'readelf -h "$OUT/$obj"'):
        if needle not in mini:
            errs.append(f"mini-build: assert de objeto "
                        f"ausente: {needle}")
    if c_src.count("return -EOPNOTSUPP;") != 3:
        errs.append("recusas -EOPNOTSUPP != 3 (validate_dt x2 "
                    "+ probe x1)")
    probe = c_src.split("mtk_connsys_mt6899_probe(struct", 1)[-1] \
        .split("mtk_connsys_mt6899_of_match", 1)[0]
    if "return -EOPNOTSUPP;" not in probe:
        errs.append("probe sem recusa -EOPNOTSUPP")
    for call in BANNED_CALLS:
        if call in c_src:
            errs.append(f"chamada proibida no driver-data: {call}")
    return errs


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parents[1]
    txt = {rel: (root / rel).read_text()
           for rel in (DTSI, RODIN, DRIVER_C, MINI, INJECT)
           + ESPELHOS if (root / rel).is_file()}
    errs = check_texts(txt)
    if errs:
        print("FAIL gps-connsys: " + "; ".join(errs))
        return 1
    print("PASS gps-connsys ro-gps-emi=0xa0000 dtsi==C soma-ro fecha "
          "sem no gps consys disabled combo off gnss-estrangeiro off "
          "3-espelhos probe recusa build compile-only "
          "2-objetos HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
