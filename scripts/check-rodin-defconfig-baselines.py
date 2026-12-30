#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Reprova divergencia entre baselines do defconfig rodin 7.3. HW=0.

NAO-FLASHABLE. Os checkers existentes guardam cada espelho isolado
(fonte-unica: defconfig x fragmentos; wireless: pins WLAN nos configs;
hwmon: pins SENSORS nos configs), mas nenhum cruza as baselines entre
si. Furos medidos em 2026-12-27 que este gate fecha:

  1. Header claim: rodin_defconfig afirmava ao mesmo tempo
     "savedefconfig canonico" e "NAO e savedefconfig: e seed", com
     contagens resolvidas (2589 =y, 908 =m) que nao batem com a
     allowlist do resolvido (1468 =y, 143 =m); docs/real afirmava
     1462 linhas/1338 simbolos p/ um arquivo de 2224 linhas.
     Claim numerico em header/docs tem de bater com o medido.
  2. WLAN: allowlist tinha WLAN=y + 5 WLAN_VENDOR_*=y
     (MICROCHIP/MORSEMICRO/NXP/PURELIFI/SILABS) sem pin off em
     nenhum espelho e fora da lista VENDORS do checker wireless,
     com CFG80211=n pinado. Universo de vendors = uniao das
     baselines; todo vendor pinado off 1x em cada espelho, presente
     no checker e ausente (=y/=m) da allowlist.
  3. SENSORS duplicados: conjunto SENSORS_* identico (1x cada, off)
     em defconfig, seed-off, fragmento hwmon e PINS do checker
     hwmon; nenhum SENSORS_*=y/=m na allowlist.
  4. HWSPINLOCK: core ligado repetido em defconfig, seed-off e
     allowlist, sem provider/DTS, ate a caca8-06 desligar defconfig/
     seed e tirar da allowlist -- mas o fragmento dono ficou ligado
     e este gate exigia as 3 baselines iguais (allowlist sem o pin
     divergia do OFF). Canon OFF: pin OFF 1x em defconfig, seed-off
     e fragmento dono declarando sem provider; ausente da allowlist
     do resolvido (DENY em check_resolved_config.py) e sem religar
     (=y/=m) em nenhum outro baseline carregado (connsys/hwmon).

Sem DEBT/allowlist de excecao: divergencia = FAIL. Arquivo ausente
= FAIL, nunca skip. Nao prova regen Kconfig (olddefconfig exige a
arvore pinada); reprova baseline velha ate o regen atualizar tudo
junto. Uso: check-rodin-defconfig-baselines.py [--root .]
Exit: 0 PASS, 1 FAIL, 2 uso/IO.
"""
import argparse
import pathlib
import re
import sys

DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED = "arch/arm64/configs/seed-off.config"
CONNSYS = "arch/arm64/configs/rodin-73-connsys.config"
HWMON_FRAG = "arch/arm64/configs/rodin-73-hwmon-ext.config"
HWSPIN_FRAG = "arch/arm64/configs/rodin-73-hwspinlock.config"
ALLOWLIST = "scripts/ci/resolved-config-allowlist.txt"
WIRELESS_CHECKER = "scripts/check-rodin-wireless-ext-disabled.py"
HWMON_CHECKER = "scripts/check-rodin-hwmon-estrangeiro.py"
DOCS = "docs/real/73-defconfig-full.md"
REQUIRED = [DEFCONFIG, SEED, CONNSYS, HWMON_FRAG, ALLOWLIST,
            WIRELESS_CHECKER, HWMON_CHECKER, DOCS]
SET = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.*)$")
UNSET = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")


def parse(text):
    """simbolo -> [valores] ancorado linha inteira ('n' = not set)."""
    out = {}
    for line in text.splitlines():
        m, u = SET.match(line), UNSET.match(line)
        if m:
            out.setdefault(m.group(1), []).append(m.group(2))
        elif u:
            out.setdefault(u.group(1), []).append("n")
    return out


def quoted(text, prefix):
    return set(re.findall(r'"(' + prefix + r'[A-Z0-9][A-Z0-9_]*)"',
                          text))


def audit_texts(texts):
    """Puro, sem IO: {relpath: conteudo} -> [findings]."""
    f = []
    for rel in REQUIRED:
        if rel not in texts:
            f.append(f"baseline ausente: {rel}")
    if f:
        return f
    defc_text = texts[DEFCONFIG]
    defc, seed = parse(defc_text), parse(texts[SEED])
    connsys, allow = parse(texts[CONNSYS]), parse(texts[ALLOWLIST])
    hwmon_frag = parse(texts[HWMON_FRAG])
    hwspin_frag = parse(texts.get(HWSPIN_FRAG, ""))
    mirrors = {DEFCONFIG: defc, SEED: seed, CONNSYS: connsys}
    allow_y = sum(v == ["y"] for v in allow.values())
    allow_m = sum(v == ["m"] for v in allow.values())

    # Duplicado dentro de qualquer baseline = divergencia latente.
    for rel, parsed in [(DEFCONFIG, defc), (SEED, seed),
                        (CONNSYS, connsys), (HWMON_FRAG, hwmon_frag),
                        (HWSPIN_FRAG, hwspin_frag), (ALLOWLIST, allow)]:
        for sym, vals in sorted(parsed.items()):
            if len(vals) > 1:
                f.append(f"{rel}: {sym} duplicado {vals}")

    # 1. Header claim x medido; docs claim x medido.
    header = "\n".join(defc_text.splitlines()[:40])
    claim = header.replace("NAO e savedefconfig canonico", "")
    if "savedefconfig canonico" in claim and (
            "NAO e savedefconfig" in header or "e seed" in header):
        f.append("header: claim contraditorio savedefconfig canonico "
                 "x seed/NAO-savedefconfig")
    n_lines = len(defc_text.splitlines())
    for claim in re.findall(
            r"[Dd]efconfig(?: COMPLETO)? \((?:seed, )?(\d+) linhas\)",
            header):
        if int(claim) != n_lines:
            f.append(f"header: claim {claim} linhas != medido "
                     f"{n_lines}")
    own_y = sum(v == ["y"] for v in defc.values())
    own_m = sum(v == ["m"] for v in defc.values())
    for cy, cm in re.findall(r"\((\d+) =y, (\d+) =m\)", header):
        if (int(cy), int(cm)) != (own_y, own_m):
            f.append(f"header: claim resolvido {cy} =y/{cm} =m != "
                     f"defconfig {own_y} =y/{own_m} =m")
    docs = texts[DOCS]
    m = re.search(r"(\d+) linhas,\s*\n?\s*(\d+) símbolos", docs)
    if not m:
        f.append(f"{DOCS}: sem claim linhas/simbolos conferivel")
    elif (int(m.group(1)), int(m.group(2))) != (n_lines, len(defc)):
        f.append(f"{DOCS}: claim {m.group(1)} linhas/"
                 f"{m.group(2)} simbolos != medido {n_lines}/"
                 f"{len(defc)}")
    for cy, cm in re.findall(r"\*\*(\d+) `=y`, (\d+) `=m`\*\*", docs):
        if (int(cy), int(cm)) != (allow_y, allow_m):
            f.append(f"{DOCS}: claim resolvido {cy} =y/{cm} =m != "
                     f"allowlist {allow_y} =y/{allow_m} =m")

    # 2. WLAN: universo = uniao das baselines, sem vendor orfao.
    vendors = set()
    for parsed in (defc, seed, connsys, allow):
        vendors |= {s for s in parsed
                    if s.startswith("CONFIG_WLAN_VENDOR_")}
    vendors |= {"CONFIG_" + s for s in
                quoted(texts[WIRELESS_CHECKER], "WLAN_VENDOR_")}
    checker_vendors = {"CONFIG_" + s for s in
                       quoted(texts[WIRELESS_CHECKER], "WLAN_VENDOR_")}
    for sym in sorted(vendors):
        for rel, parsed in mirrors.items():
            if parsed.get(sym) != ["n"]:
                f.append(f"WLAN {sym}: pin off 1x ausente em {rel} "
                         f"(={parsed.get(sym)})")
        if sym not in checker_vendors:
            f.append(f"WLAN {sym}: fora da lista VENDORS de "
                     f"{WIRELESS_CHECKER}")
        if allow.get(sym) in (["y"], ["m"]):
            f.append(f"WLAN {sym}={allow[sym][0]} na allowlist do "
                     f"resolvido, pinado off nos espelhos")
    # WLAN=y sozinho NAO reprova: e o menu bool do resolvido
    # conhecido-bom (snapshot exato da allowlist, mini-build);
    # com CFG80211=n e todo vendor pinado off (acima) nenhum
    # driver wireless compila. Reprova vendor =y/=m, nao o menu.

    # 3. SENSORS: mesmo conjunto off 1x nos 4 espelhos.
    def sensors(parsed):
        return {s for s in parsed if s.startswith("CONFIG_SENSORS_")}
    checker_sensors = {"CONFIG_" + s for s in
                       quoted(texts[HWMON_CHECKER], "SENSORS_")}
    ref = sensors(defc)
    for rel, got in [(SEED, sensors(seed)),
                     (HWMON_FRAG, sensors(hwmon_frag)),
                     (HWMON_CHECKER, checker_sensors)]:
        if got != ref:
            f.append(f"SENSORS divergente em {rel}: so-la="
                     f"{sorted(got - ref)} faltando="
                     f"{sorted(ref - got)}")
    for rel, parsed in [(DEFCONFIG, defc), (SEED, seed),
                        (HWMON_FRAG, hwmon_frag)]:
        for sym in sorted(sensors(parsed)):
            if parsed[sym] != ["n"]:
                f.append(f"SENSORS {sym}={parsed[sym]} em {rel}, "
                         f"esperado pin off 1x")
    for sym in sorted(sensors(allow)):
        if allow[sym] in (["y"], ["m"]):
            f.append(f"SENSORS {sym}={allow[sym][0]} na allowlist")

    # 4. HWSPINLOCK OFF: defconfig/seed/fragmento pin OFF 1x,
    # allowlist sem o pin (resolvido reprova via DENY).
    frag = hwspin_frag
    vals = {rel: p.get("CONFIG_HWSPINLOCK") for rel, p in
            [(DEFCONFIG, defc), (SEED, seed), (HWSPIN_FRAG, frag)]}
    if any(v != ["n"] for v in vals.values()):
        f.append(f"HWSPINLOCK divergente entre baselines: {vals} "
                 f"(esperado pin OFF 1x em defconfig/seed/fragmento)")
    if HWSPIN_FRAG not in texts:
        f.append(f"HWSPINLOCK=n sem fragmento dono {HWSPIN_FRAG} "
                 f"com o mesmo valor 1x")
    elif "sem provider" not in texts[HWSPIN_FRAG]:
        f.append(f"{HWSPIN_FRAG}: nao declara 'sem provider' "
                 f"(core sem provider/DTS nao liga sem prova)")
    if "CONFIG_HWSPINLOCK" in allow:
        f.append(f"HWSPINLOCK divergente: allowlist resolvida lista "
                 f"{allow['CONFIG_HWSPINLOCK']} (esperado ausente)")
    # Canon OFF vale p/ todo baseline carregado: fragmento alheio
    # (connsys/hwmon) religando o core sem provider tambem diverge,
    # mesmo com defconfig/seed/fragmento dono pinados off.
    for rel, parsed in [(CONNSYS, connsys), (HWMON_FRAG, hwmon_frag)]:
        if parsed.get("CONFIG_HWSPINLOCK", ["n"]) != ["n"]:
            f.append(f"HWSPINLOCK={parsed['CONFIG_HWSPINLOCK']} em "
                     f"{rel}, canon OFF sem provider (esperado "
                     f"ausente ou pin off 1x)")
    return f


def load(root):
    texts = {}
    for rel in REQUIRED + [HWSPIN_FRAG]:
        p = pathlib.Path(root) / rel
        if p.is_file():
            texts[rel] = p.read_text()
    return texts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    findings = audit_texts(load(args.root))
    for finding in findings:
        print(f"FAIL {finding}")
    print("PASS baselines defconfig consistentes (NAO-FLASHABLE, "
          "HW=0)" if not findings else
          f"FAIL baselines: {len(findings)} divergencia(s)")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
