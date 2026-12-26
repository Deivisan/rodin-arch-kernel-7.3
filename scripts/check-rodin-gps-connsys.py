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
#     sem request_firmware/ioremap/regulator/clk prepare-enable.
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
# Familia ancorada: GNSS e GNSS_*; GNSSX (outro simbolo) nao casa.
GNSS_ON = re.compile(r"^CONFIG_GNSS(?:_[A-Z0-9_]+)?=[ym](?:\s|$)", re.M)
GPS_RO = 0x0A0000
BANNED_CALLS = ("request_firmware(", "ioremap(", "regulator_enable(",
                "clk_prepare_enable(")


def check_texts(txt):
    """txt: {rel: conteudo} -> lista de erros (vazia = PASS)."""
    errs = [f"missing file {rel}"
            for rel in (DTSI, RODIN, DRIVER_C) + ESPELHOS
            if rel not in txt]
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
    m = re.search(r"&consys \{([^}]*)\}", rodin)
    if not m or 'status = "disabled";' not in m.group(1):
        errs.append("&consys override disabled ausente em rodin.dts")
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
    if "return -EOPNOTSUPP;" not in c_src:
        errs.append("probe sem recusa -EOPNOTSUPP")
    for call in BANNED_CALLS:
        if call in c_src:
            errs.append(f"chamada proibida no driver-data: {call}")
    return errs


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parents[1]
    txt = {rel: (root / rel).read_text()
           for rel in (DTSI, RODIN, DRIVER_C) + ESPELHOS
           if (root / rel).is_file()}
    errs = check_texts(txt)
    if errs:
        print("FAIL gps-connsys: " + "; ".join(errs))
        return 1
    print("PASS gps-connsys ro-gps-emi=0xa0000 dtsi==C soma-ro fecha "
          "sem no gps consys disabled combo off gnss-estrangeiro off "
          "3-espelhos probe recusa HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
