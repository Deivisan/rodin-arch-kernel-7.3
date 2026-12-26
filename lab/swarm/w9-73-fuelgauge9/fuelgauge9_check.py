"""Checker fail-closed w9-73-fuelgauge9 (offline, HW=0, NAO-FLASHABLE).

Valida apenas plausibilidade interna de uma serie sintetica:
coulomb counting x delta SoC, monotonia do SoC por sinal da corrente
e coerencia tensao/corrente/temperatura. Nunca alega calibracao,
nunca declara SoC confiavel, authorizes=false sempre.
Exit: 0 teto offline, 1 bloqueado, 2 erro de leitura/uso.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuelgauge9_model as m  # noqa: E402

TOKENS_EXECUCAO = ("fastboot", "modprobe", "devmem", "i2cset", "i2cget",
                   "/sys/", "insmod", "flash-boot", "reboot-now")
RE_IP = re.compile(r"\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
HOME = "/ho" + "me/"


def _norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore") \
        .decode().lower()


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validar(plano):
    b = []
    if not isinstance(plano, dict):
        return ["plano-nao-objeto"]
    if set(plano) != m.CHAVES_PLANO:
        b.append("chaves-plano-divergentes")
    if plano.get("lane") != m.LANE:
        b.append("lane-divergente")
    if plano.get("kernel") != m.KERNEL:
        b.append("kernel-divergente")
    if plano.get("rotulo") != m.ROTULO:
        b.append("rotulo-nao-flashable-ausente")
    if plano.get("veredito") != m.VEREDITO:
        b.append("veredito-divergente")
    if not _int(plano.get("prova_hw")) or plano.get("prova_hw") != 0:
        b.append("prova-hw-nao-zero")
    for flag in ("authorizes", "executar", "calibracao_alegada",
                 "soc_confiavel"):
        if plano.get(flag) is not False:
            b.append(f"{flag}-nao-false-estrito")
    if plano.get("gauge_status") != m.GAUGE_STATUS:
        b.append("gauge-alegado-provado-7.3")
    if plano.get("chip_referencia") != m.CHIP_REFERENCIA:
        b.append("chip-referencia-divergente")
    # Constantes de desenho fixas no modelo: plano nao alarga tolerancia
    # nem troca a referencia para fazer a serie passar.
    if plano.get("capacidade_referencia_mah") != m.CAPACIDADE_REFERENCIA_MAH:
        b.append("capacidade-referencia-divergente-modelo")
    if plano.get("tolerancia_soc_x10") != m.TOLERANCIA_SOC_X10:
        b.append("tolerancia-divergente-modelo")
    if plano.get("acoes_agora") != []:
        b.append("acoes-agora-nao-vazias")
    proibidos = plano.get("proibidos")
    if (not isinstance(proibidos, list)
            or len(proibidos) != len(set(map(str, proibidos)))
            or not m.PROIBIDOS_OBRIGATORIOS.issubset(set(proibidos))):
        b.append("proibidos-incompletos-ou-duplicados")
    if not isinstance(plano.get("lacuna_geral"), str) \
            or not plano["lacuna_geral"].strip():
        b.append("lacuna-geral-vazia")

    amostras = plano.get("amostras")
    if not isinstance(amostras, list) or len(amostras) < 3:
        b.append("amostras-insuficientes")
        amostras = amostras if isinstance(amostras, list) else []
    for i, a in enumerate(amostras):
        if not isinstance(a, dict) or set(a) != m.CHAVES_AMOSTRA:
            b.append(f"amostra-{i}-chaves-divergentes")
            continue
        for campo in ("t_s", "vbat_mv", "ibat_ma", "temp_dc", "soc_x10"):
            if not _int(a[campo]):
                b.append(f"amostra-{i}-{campo}-nao-inteiro")
        if not all(_int(a[c]) for c in
                   ("t_s", "vbat_mv", "ibat_ma", "temp_dc", "soc_x10")):
            continue
        if not m.VBAT_MV_MIN <= a["vbat_mv"] <= m.VBAT_MV_MAX:
            b.append(f"amostra-{i}-vbat-implausivel")
        if not m.IBAT_MA_MIN <= a["ibat_ma"] <= m.IBAT_MA_MAX:
            b.append(f"amostra-{i}-ibat-implausivel")
        if not m.TEMP_DC_MIN <= a["temp_dc"] <= m.TEMP_DC_MAX:
            b.append(f"amostra-{i}-temp-implausivel")
        if not m.SOC_X10_MIN <= a["soc_x10"] <= m.SOC_X10_MAX:
            b.append(f"amostra-{i}-soc-fora-faixa")
        if a["modo"] not in m.MODOS or a["modo"] != m.modo_esperado(a["ibat_ma"]):
            b.append(f"amostra-{i}-modo-incoerente-sinal-corrente")
        if a["fonte"] != m.FONTE:
            b.append(f"amostra-{i}-fonte-nao-sintetica")
        if not isinstance(a["lacuna"], str) or not a["lacuna"].strip():
            b.append(f"amostra-{i}-lacuna-vazia")

    ok = [a for a in amostras if isinstance(a, dict)
          and set(a) == m.CHAVES_AMOSTRA
          and all(_int(a[c]) for c in
                  ("t_s", "vbat_mv", "ibat_ma", "temp_dc", "soc_x10"))]
    if len(ok) == len(amostras) and len(ok) >= 3:
        for i, (a, c) in enumerate(zip(ok, ok[1:])):
            dt = c["t_s"] - a["t_s"]
            if not m.DT_S_MIN <= dt <= m.DT_S_MAX:
                b.append(f"passo-{i}-dt-invalido")
                continue
            dsoc = c["soc_x10"] - a["soc_x10"]
            i_media = (a["ibat_ma"] + c["ibat_ma"]) / 2.0
            # Monotonia: SoC nao sobe descarregando nem cai carregando
            # alem da deriva de desenho; em repouso quase nao deriva.
            if i_media < -m.BANDA_REPOUSO_MA and dsoc > m.DERIVA_REPOUSO_MAX_X10:
                b.append(f"passo-{i}-soc-sobe-em-descarga")
            if i_media > m.BANDA_REPOUSO_MA and dsoc < -m.DERIVA_REPOUSO_MAX_X10:
                b.append(f"passo-{i}-soc-cai-em-carga")
            if abs(i_media) <= m.BANDA_REPOUSO_MA \
                    and abs(dsoc) > m.DERIVA_REPOUSO_MAX_X10:
                b.append(f"passo-{i}-soc-deriva-em-repouso")
            if abs(c["vbat_mv"] - a["vbat_mv"]) > m.DV_POR_PASSO_MAX_MV:
                b.append(f"passo-{i}-salto-vbat-implausivel")
            if abs(c["ibat_ma"] - a["ibat_ma"]) > m.DI_POR_PASSO_MAX_MA:
                b.append(f"passo-{i}-salto-ibat-implausivel")
            if abs(c["temp_dc"] - a["temp_dc"]) / dt > m.DTEMP_DC_POR_S_MAX:
                b.append(f"passo-{i}-taxa-temp-implausivel")
            # Coerencia grosseira V x SoC em saltos grandes.
            if dsoc >= m.SOC_SALTO_X10 and \
                    a["vbat_mv"] - c["vbat_mv"] > m.VBAT_INVERSAO_MAX_MV:
                b.append(f"passo-{i}-vbat-inverte-contra-soc")
            if dsoc <= -m.SOC_SALTO_X10 and \
                    c["vbat_mv"] - a["vbat_mv"] > m.VBAT_INVERSAO_MAX_MV:
                b.append(f"passo-{i}-vbat-inverte-contra-soc")
        # Coulomb counting: integral da corrente x delta SoC total.
        previsto = m.soc_delta_previsto_x10(ok)
        observado = ok[-1]["soc_x10"] - ok[0]["soc_x10"]
        if abs(observado - previsto) > m.TOLERANCIA_SOC_X10:
            b.append("coulomb-diverge-delta-soc")

    # Varredura de tokens de execucao / identificador proibido.
    textos = [plano.get("lacuna_geral", "")]
    textos += [a.get("lacuna", "") for a in amostras if isinstance(a, dict)]
    for texto in textos:
        if not isinstance(texto, str):
            continue
        norm = _norm(texto)
        if any(tok in norm for tok in TOKENS_EXECUCAO) \
                or HOME in texto or RE_IP.search(texto):
            b.append("token-execucao-ou-identificador-proibido")
            break
    return sorted(set(b))


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"veredito": m.BLOQUEADO, "authorizes": False,
                          "erro": "uso: fuelgauge9_check.py <plano.json>"}))
        return 2
    try:
        plano = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except Exception as exc:  # leitura/parse: fail-closed
        print(json.dumps({"veredito": m.BLOQUEADO, "authorizes": False,
                          "erro": type(exc).__name__}))
        return 2
    bloqueadores = validar(plano)
    teto = not bloqueadores
    print(json.dumps({
        "veredito": m.TETO if teto else m.BLOQUEADO,
        "authorizes": False, "executar": False,
        "calibracao_alegada": False, "soc_confiavel": False,
        "prova_hw": 0, "rotulo": m.ROTULO,
        "bloqueadores": bloqueadores,
    }, ensure_ascii=False, sort_keys=True))
    return 0 if teto else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
