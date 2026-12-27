#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Checker deterministico patch -> subsistema (21) do rodin 7.3.

Problema que resolve: o apply-check da CI prova que a serie inteira
(patches/rodin/series) aplica sobre a base pinada, mas o log nao diz
QUAL subsistema cada patch sustenta. Sem esse mapeamento no log, as
21 celulas *:patch nao sao promoviveis (criterio P1-P7,
CRITERIO-DOC-PATCH.md: uma run so sustenta varias celulas se cada uma
tiver afirmacao propria verificada naquela run).

Regra (honesta, anti-inflacao):
  - Le patches/rodin/series + o Subject de cada patch (so texto;
    nenhum patch e aplicado/executado aqui).
  - Classifica cada patch nos 21 subsistemas pelas MESMAS regras de
    tema do mapa staging (gerar_mapa.py, base c05b172): primario =
    tema que aparece primeiro no nome do arquivo + Subject.
  - So o primario conta. Patch em que o subsistema aparece so como
    secundario NAO promove (ex.: wifi-bt so aparece 1x como
    secundario no 0112 consys/wifi -> continua sem patch).
  - Emite, na ordem fixa dos 21, uma linha por subsistema:
        PASS patch <subsistema> n=<primarios>      (n >= 1)
        FAIL patch <subsistema> n=0 sem-patch-primario
  - Integridade fail-closed: series vazia/ausente, entrada duplicada,
    arquivo ausente/vazio ou sem Subject = FAIL integridade, rc=1,
    sem nenhuma linha PASS (mapa nao confiavel nao promove nada).

Gate / rc:
  - Sem --gate: gate = os 21. rc=1 enquanto houver subsistema sem
    patch primario (nenhum desde o 0134 modem-ccci;
camera/nfc/fingerprint/wifi-bt entraram com 0130-0133). E o
retrato honesto completo.
  - --gate a,b,c: rc=0 sse todos os listados tem n>=1. E assim que a
    CI usa: a lista de promovidos fica explicita no workflow
    (auditavel); acrescentar um subsistema sem patch primario a
    lista quebra a CI, e remover/trocar o unico patch de um
    subsistema do gate tambem quebra (teste negativo P5).
  - As linhas PASS/FAIL dos 21 sao sempre impressas, gate ou nao:
    o log da CI carrega o mapeamento inteiro, nao so o recorte.

NAO-FLASHABLE, HW=0. Nada aqui autoriza flash/reboot/UFS.
Uso:
  python3 scripts/check-rodin-patch-subsistema.py [--root DIR]
          [--gate sub1,sub2,...] [--series patches/rodin/series]
"""
import argparse
import pathlib
import re
import sys
from collections import Counter

SUBS = ["boot-dt", "clocks", "pinctrl", "iommu-smi", "display", "gpu",
        "touch", "audio", "modem-ccci", "wifi-bt", "gps-connsys",
        "camera", "sensores", "termica-lvts", "charger", "usb", "ufs",
        "suspend", "opp-cpufreq", "nfc", "fingerprint"]

# Regras tema -> subsistema sobre nome do arquivo + Subject, identicas
# as do mapa staging (gerar_mapa.py). Infra fora dos 21 (spmi/
# regulator/pmdomain/mailbox/i2c/spi/mfd/rtc/pci/gce) nao tem regra:
# cai em sem-subsistema se nenhum tema casar, e nao promove celula.
RULES = [
    ("fingerprint", r"fingerprint|fpc10|goodix.*\bfp\b"),
    ("nfc", r"\bnfc\b|pn553|st21nfc"),
    ("camera", r"camera|imgsys|seninf|vcodec|\bcam\b"),
    ("touch", r"gt9916|goodix|touchscreen|\btouch\b"),
    ("charger", r"charger|fuel-gauge|fuel_gauge|bq28z610|\bbattery\b"),
    ("audio", r"\bsound\b|\bafe\b|asoc|\baudio\b|speaker|mt6899-afe"),
    ("modem-ccci", r"ccci|\bmodem\b|cldma"),
    ("wifi-bt", r"wifi|wlan|bluetooth|\bbt\b"),
    ("gps-connsys", r"consys|connsys|\bgps\b|gnss"),
    ("termica-lvts", r"lvts|thermal"),
    ("sensores", r"sensor|accel|gyro|magnetometer|auxadc|proximity"),
    ("display", r"\bdrm\b|dsi[0-9]?\b|panel|display|\bdisp\b|simpledrm|sysfb|videolfb|o10|mmsys|ovlsys|ovl0|dsiphy"),
    ("gpu", r"panthor|mali|\bgpu\b|gpueb|\bmfg\b"),
    ("iommu-smi", r"iommu|\bsmi\b|larb"),
    ("ufs", r"\bufs\b|ufsphy|ufs-phy"),
    ("usb", r"\busb\b|mtu3|ssusb|typec"),
    ("opp-cpufreq", r"cpufreq|\bopp\b"),
    ("suspend", r"suspend|\bpsci\b|\bidle\b|\bscp\b|sleep|wakeup"),
    ("clocks", r"\bclk\b|clock|topckgen|apmixedsys|vlp_cksys|ulposc|\bpll\b|clocks"),
    ("pinctrl", r"pinctrl|pinfunc|\bgpio\b|\beint\b"),
]
BOOT = r"defconfig|configs|reserved|gic|uart|serial|pstore|ramoops|cgroup|tickless|\bdts\b"


def classify(name, subject):
    """Subsistemas do patch, primario primeiro (ordem de aparicao)."""
    text = (name + " " + subject).lower()
    hits = []
    for sub, pat in RULES:
        m = re.search(pat, text)
        if m:
            hits.append((m.start(), sub))
    hits.sort()
    subs = [s for _, s in hits]
    # boot-dt: tema generico de boot/DT/defconfig; DTS de tema
    # especifico nao ganha boot-dt, salvo defconfig/configs.
    if re.search(BOOT, text) and (not subs or re.search(r"defconfig|configs", text)):
        subs.append("boot-dt")
    return subs


def subject_of(text):
    m = re.search(r"^Subject: (?:\[PATCH[^\]]*\]\s*)?(.*(?:\n[ \t].*)*)$",
                  text, re.M)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def mapear(root, series_rel):
    """Retorna (primarios: Counter, qualquer: Counter, total, erros)."""
    erros = []
    series_path = root / series_rel
    if not series_path.is_file():
        return Counter(), Counter(), 0, [f"series ausente: {series_rel}"]
    names = [l.strip() for l in series_path.read_text(errors="strict").splitlines()
             if l.strip() and not l.startswith("#")]
    if not names:
        erros.append("series vazia")
    dup = [n for n, c in Counter(names).items() if c > 1]
    if dup:
        erros.append(f"series com duplicados: {','.join(sorted(dup))}")
    primarios, qualquer = Counter(), Counter()
    for name in names:
        p = series_path.parent / name
        if not p.is_file() or p.stat().st_size == 0:
            erros.append(f"patch ausente/vazio na series: {name}")
            continue
        subject = subject_of(p.read_text(errors="strict"))
        if not subject:
            erros.append(f"patch sem Subject: {name}")
            continue
        subs = classify(name, subject)
        if subs:
            primarios[subs[0]] += 1
            qualquer.update(subs)
        else:
            primarios["sem-subsistema"] += 1
    return primarios, qualquer, len(names), erros


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--series", default="patches/rodin/series")
    ap.add_argument("--gate", default="",
                    help="lista separada por virgula; vazio = os 21")
    args = ap.parse_args(argv)
    gate = [g.strip() for g in args.gate.split(",") if g.strip()] or list(SUBS)
    desconhecidos = [g for g in gate if g not in SUBS]
    if desconhecidos:
        print(f"FAIL patch gate subsistema-desconhecido: "
              f"{','.join(desconhecidos)}", file=sys.stderr)
        return 1
    primarios, qualquer, total, erros = mapear(pathlib.Path(args.root),
                                               args.series)
    if erros:
        for e in erros:
            print(f"FAIL patch integridade {e}")
        return 1
    print(f"# serie {args.series}: {total} patches, "
          f"sem-subsistema n={primarios.get('sem-subsistema', 0)} "
          f"(infra fora dos 21, nao promove celula) HW=0 NAO-FLASHABLE")
    for sub in SUBS:
        n = primarios.get(sub, 0)
        if n >= 1:
            print(f"PASS patch {sub} n={n}")
        else:
            print(f"FAIL patch {sub} n=0 sem-patch-primario "
                  f"(qualquer-posicao={qualquer.get(sub, 0)}) nao-promovido")
    faltam = [g for g in gate if primarios.get(g, 0) < 1]
    if faltam:
        print(f"FAIL patch gate sem-patch-primario: {','.join(faltam)}")
        return 1
    print(f"PASS patch gate {','.join(gate)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
