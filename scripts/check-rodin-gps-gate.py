#!/usr/bin/env python3
# Fail-closed: gate GPS do connsys MT6899 (rodin, Linux 7.3).
#
# NAO-FLASHABLE, HW=0.  Prova, sem inventar no/compatible de GPS:
#   - constantes do gate todas 0 (hw/combo/firmware/transporte/no),
#     definidas exatamente 1x e sem #undef (lote0450: "#undef X" +
#     "#define X 1" apos o pin 0 passava -- o search via o 1o define
#     e o compilador usava o ultimo); idem tetos do parser;
#   - probe chama rodin_gps_gate_check() e devolve o rc, sem
#     of_match_table/compatible e sem caminho de sucesso;
#   - start/stop/assistencia sem "return 0" (so parser -EINVAL ou
#     gate -EPERM por construcao);
#   - parser com tetos (MAX_LEN 64, HDR 8, sats 32, ranges lat/lon)
#     e CRC; nenhuma chamada proibida (firmware/UART/MMIO/clock/
#     regulator/GNSS subsystem) nos fontes novos;
#   - Kconfig sem default y/m, Makefile obj- casa com o simbolo e
#     fragmento de config pinado "is not set" exatamente 1x.
# Flip de qualquer constante/simbolo sem prova de HW quebra aqui.
#
# Usage: check-rodin-gps-gate.py [tree-root]
# Exit 0 = PASS, 1 = FAIL com motivos.
import pathlib
import re
import sys

GATE_H = "drivers/gnss/rodin-gps-gate.h"
GATE_C = "drivers/gnss/rodin-gps-gate.c"
DRIVER_C = "drivers/gnss/rodin-gps-driver.c"
KCONFIG = "drivers/gnss/Kconfig.rodin-gps-gate"
MAKEFILE = "drivers/gnss/Makefile.rodin-gps-gate"
FRAG = "arch/arm64/configs/rodin-73-gps-gate.config"
FILES = (GATE_H, GATE_C, DRIVER_C, KCONFIG, MAKEFILE, FRAG)
CONSTANTS = ("RODIN_GPS_HW_MEASURED", "RODIN_GPS_COMBO_OWNER_READY",
             "RODIN_GPS_FIRMWARE_MEASURED",
             "RODIN_GPS_TRANSPORT_MEASURED", "RODIN_GPS_NODE_ENABLED")
BANNED = ("request_firmware(", "ioremap(", "regulator_enable(",
          "clk_prepare_enable(", "serdev_", "gnss_register",
          "of_match_table", ".compatible", "status = \"okay\"")


def check_texts(txt):
    """txt: {rel: conteudo} -> lista de erros (vazia = PASS)."""
    errs = [f"missing file {rel}" for rel in FILES if rel not in txt]
    if errs:
        return errs
    h, c, drv = txt[GATE_H], txt[GATE_C], txt[DRIVER_C]

    # Pin unico: search do 1o "#define X 0" nao basta -- #undef +
    # redefinicao posterior muda o valor que o compilador ve.
    def pin_unico(nome):
        return (len(re.findall(rf"^#define {nome}\b", h, re.M)) == 1
                and not re.search(rf"^#undef {nome}\b", h, re.M))
    for const in CONSTANTS:
        if not pin_unico(const) or \
                not re.search(rf"^#define {const}\s+0\s*$", h, re.M):
            errs.append(f"{const} nao esta pinado em 0 "
                        "(define unico, sem #undef)")
    for needle in ("#define RODIN_GPS_MSG_MAX_LEN\t\t64",
                   "#define RODIN_GPS_MSG_HDR_LEN\t\t8",
                   "#define RODIN_GPS_MSG_MAX_SATS\t\t32",
                   "RODIN_GPS_LAT_MAX_UDEG\t\t90000000",
                   "RODIN_GPS_LON_MAX_UDEG\t\t180000000"):
        nome = re.search(r"(RODIN_GPS_\w+)", needle).group(1)
        if needle not in h or not pin_unico(nome):
            errs.append(f"teto do parser ausente/alterado: {needle!r}")
    if "rodin_gps_gate_check(&st)" not in drv:
        errs.append("probe nao chama rodin_gps_gate_check(&st)")
    if "return rc;" not in drv or "return -EPERM;" not in drv:
        errs.append("probe sem devolucao fail-closed do gate")
    if "return 0;" in drv:
        errs.append("probe com caminho de sucesso (return 0)")
    # Actuation: nenhum return 0 fora do gate_check/parser.
    actuate = c.split("rodin_gps_actuate", 1)[-1]
    if "return 0" in actuate:
        errs.append("start/stop/assistencia com return 0")
    if "return rodin_gps_gate_check(&st);" not in c:
        errs.append("actuacao nao termina no gate -EPERM")
    for fn in ("rodin_gps_start", "rodin_gps_stop", "rodin_gps_assist"):
        if fn not in c or fn not in h:
            errs.append(f"{fn} ausente em gate.c/.h")
    if "crc16_update" not in c or "-EINVAL" not in c:
        errs.append("parser sem CRC/-EINVAL")
    for rel in (GATE_H, GATE_C, DRIVER_C):
        for call in BANNED:
            # Comentarios que negam o recurso nao sao chamada.
            body = re.sub(r"/\*.*?\*/", "", txt[rel], flags=re.S)
            body = re.sub(r"//.*", "", body)
            if call in body:
                errs.append(f"chamada/recurso proibido em {rel}: {call}")
    if re.search(r"^\s*default\s+[ym]\b", txt[KCONFIG], re.M):
        errs.append("Kconfig com default y/m")
    if "config RODIN_GPS_GATE" not in txt[KCONFIG]:
        errs.append("simbolo RODIN_GPS_GATE ausente no Kconfig")
    if "obj-$(CONFIG_RODIN_GPS_GATE) += rodin-gps-gate.o " \
            "rodin-gps-driver.o" not in txt[MAKEFILE]:
        errs.append("Makefile fragment nao casa obj-/simbolo")
    lines = txt[FRAG].splitlines()
    if lines.count("# CONFIG_RODIN_GPS_GATE is not set") != 1:
        errs.append("fragmento sem pin off exatamente 1x")
    if re.search(r"^CONFIG_RODIN_GPS_GATE=[ym]", txt[FRAG], re.M):
        errs.append("CONFIG_RODIN_GPS_GATE habilitado no fragmento")
    return errs


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parents[1]
    txt = {rel: (root / rel).read_text()
           for rel in FILES if (root / rel).is_file()}
    errs = check_texts(txt)
    if errs:
        for err in errs:
            print(f"FAIL gps-gate: {err}")
        return 1
    print("PASS gps-gate: gate -EPERM, parser limitado, disabled")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
