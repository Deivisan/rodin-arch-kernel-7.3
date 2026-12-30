#!/usr/bin/env python3
"""Estrutura thermal-zones/cooling-maps LVTS MT6899 (rodin 7.3).

Angulo nao coberto pelos checkers existentes (medido em 8afb8f1):
check_lvts_calib_cooling.py conta temperature/hysteresis/type em
lista plana global e check-rodin-cpufreq-cooling.py resolve so o
label de cooling-device. Nenhum valida, por zona: trip unico/
monotonico, histerese < temperatura, critical como maior trip,
nem cooling-map: trip=<&label> pendurado ou de outra zona,
contribution fora de 0..100, cooling-min-level > cooling-max-level.
Um cooling-map com referencia quebrada/invertida passava.

Fail-closed, somente leitura, sem flip: zona/cooler seguem como
estao (disabled, HW=0/190, NAO-FLASHABLE). Cooling-map presente
continua exigindo as provas dos checkers de calibracao/cpufreq;
este so garante que, se existir, e estruturalmente sano.

Endurecimento vigia-1913 (fail-open medido no original): status da
zona nao era lido (status="okay" passava = flip contrabandeado),
uma segunda thermal-zones era ignorada (so a primeira era lida),
filho desconhecido da zona (ex.: cooling-map no singular) era
pulado em silencio sem validar o conteudo, referencias com
contrabando apos virgula (thermal-sensors/trip/cooling-device com
segunda referencia) passavam, chave extra/duplicada em zona/trip/
map nao era rejeitada, canal LVTS fora de 0..28 passava e
cooling-device podia apontar para no sem #cooling-cells (delegacao
morta) ou com numero de celulas divergente. Agora: exatamente uma
thermal-zones, status="disabled" unico por zona, allowlist de
propriedades/filhos sem duplicadas, valores em forma cheia (sem
contrabando), canal 0..28, cooling-map completo e alvo com
#cooling-cells compativel. Qualquer texto nao parseado reprova.

Endurecimento thermal-2310 (fail-open medido em 2abcc0a): o
override fora da zona so era barrado na forma &label { de
zona/trip. As formas equivalentes do dtc passavam e reescreviam
o corpo conferido sem passar por aqui: path-ref
&{/thermal-zones/<zona>} { status = "okay"; } (flip) ou
&{/thermal-zones} { zona-nova... } (zona contrabandeada),
/delete-node/ &trip ou &{/thermal-zones/...} fora da zona,
overlay fragment target=<&trip>/target-path="/thermal-zones/..."
e override &cooling-device { #cooling-cells = <0>; } mudando as
celulas validadas. Pior: strip_comments nao era string-aware,
entao "/*" ... "*/" (ou "//" ate o fim da linha) dentro de
strings apagava da vista do checker uma segunda thermal-zones
inteira que o dtc funde na primeira. Agora: comentarios so fora
de string (mesma forma do check-lvts-overlay-forma.py) e toda
forma de override/delete/overlay mirando thermal-zones, zona,
trip ou cooling-device validado reprova.

Uso: check-lvts-thermal-map.py --dts FILE  (FILE=- le stdin)
"""
import argparse
import json
import re
import sys

TRIP_TYPES = {"active", "passive", "hot", "critical"}
GOVERNORS = {"step_wise", "fair_share", "userspace", "user_space",
             "power_allocator", "bang_bang", "low_limits"}
ZONE_PROPS = {"status", "polling-delay", "polling-delay-passive",
              "thermal-sensors", "thermal-governor",
              "sustainable-power", "coefficients"}
TRIP_PROPS = {"temperature", "hysteresis", "type"}
MAP_PROPS = {"trip", "cooling-device", "contribution",
             "cooling-min-level", "cooling-max-level"}
LVTS_CHANNEL_MAX = 28  # mt6899.dtsi: canais LVTS 0-28 (29 zonas)
INT = r"(?:0[xX][0-9a-fA-F]+|\d+)"
PROP_RE = re.compile(r"([#\w][\w#,-]*)\s*(?:=\s*([^;]*?))?\s*;")


def strip_comments(s):
    """Remove /* */ e // sem apagar conteudo entre aspas.

    Sem isto, "/*" numa string apagava ate o proximo "*/" (em
    outra string) um trecho inteiro que o dtc le normalmente:
    diferencial de parser, contrabando invisivel ao checker.
    """
    out, i, n = [], 0, len(s)
    while i < n:
        if s.startswith("/*", i):
            end = s.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
        elif s.startswith("//", i):
            end = s.find("\n", i)
            i = n if end < 0 else end
        elif s[i] in "\"'":
            q, j = s[i], i + 1
            while j < n:
                if s[j] == "\\":
                    j += 2
                    continue
                if s[j] == q:
                    j += 1
                    break
                if s[j] == "\n" and q == "'":
                    break
                j += 1
            out.append(s[i:j])
            i = j
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def block(s, start):
    """Retorna (corpo, fim) do bloco {..} cujo '{' esta em start."""
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[start + 1:i], i + 1
    return None, len(s)


def children(body):
    """Filhos diretos: (lista (label|None, nome, corpo, ini, fim),
    desbalanceado). Bloco sem fechar nao trunca em silencio."""
    out, i, n = [], 0, len(body)
    while i < n:
        m = re.compile(
            r"(?:([\w-]+)\s*:\s*)?([\w@,.-]+)\s*\{").search(body, i)
        if not m:
            break
        inner, end = block(body, m.end() - 1)
        if inner is None:
            return out, True
        out.append((m.group(1), m.group(2), inner, m.start(), end))
        i = end
    return out, False


def direct_text(body, kids):
    """Texto proprio do no, sem os blocos dos filhos diretos."""
    parts, pos = [], 0
    for _label, _name, _inner, start, end in kids:
        parts.append(body[pos:start])
        pos = end
    parts.append(body[pos:])
    return "".join(parts)


def parse_props(text):
    """Propriedades diretas; (dict nome->valor, erros_de_parse).

    Qualquer residuo fora de `nome [= valor];` e `;` solto (fecho de
    filho) reprova: nada e pulado em silencio.
    """
    props, bad, pos = {}, [], 0
    for m in PROP_RE.finditer(text):
        if text[pos:m.start()].strip(" \t\r\n;"):
            bad.append(text[pos:m.start()].strip()[:40])
        name, value = m.group(1), m.group(2)
        if name in props:
            bad.append(f"DUPLICADA:{name}")
        if value is None:
            bad.append(f"SEM_VALOR:{name}")
        props[name] = (value or "").strip()
        pos = m.end()
    if text[pos:].strip(" \t\r\n;"):
        bad.append(text[pos:].strip()[:40])
    return props, bad


def check_props(tag, text, allowed, required, errors):
    props, bad = parse_props(text)
    for b in bad:
        errors.append(f"{tag}:PROP_{b}")
    for name in props:
        if name not in allowed:
            errors.append(f"{tag}:CHAVE_EXTRA:{name}")
    for name in required:
        if name not in props:
            errors.append(f"{tag}:CHAVE_AUSENTE:{name}")
    return props


def cell_int(value):
    m = re.fullmatch(rf"<\s*({INT})\s*>", value or "")
    return int(m.group(1), 0) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dts", required=True)
    args = ap.parse_args()
    raw = sys.stdin.read() if args.dts == "-" else \
        open(args.dts, encoding="utf-8").read()
    dts = strip_comments(raw)
    errors = []

    tz_hits = list(re.finditer(r"(?<![\w-])thermal-zones\s*\{", dts))
    if not tz_hits:
        print(json.dumps({"ok": False,
                          "errors": ["SEM_THERMAL_ZONES"]}))
        return 1
    if len(tz_hits) > 1:
        errors.append(f"THERMAL_ZONES_DUPLICADA:{len(tz_hits)}")
    tz, _ = block(dts, tz_hits[0].end() - 1)
    if tz is None:
        print(json.dumps({"ok": False,
                          "errors": errors + ["THERMAL_ZONES_ABERTA"]}))
        return 1
    if "/delete-node/" in tz or "/delete-property/" in tz:
        errors.append("DELETE_DENTRO_THERMAL_ZONES")
    for s in re.findall(r'"([^"]*)"', tz):
        if any(c in s for c in "{};"):
            errors.append(f"STRING_ESTRUTURAL:{s[:40]}")
    zones, unbalanced = children(tz)
    if unbalanced:
        errors.append("THERMAL_ZONES_DESBALANCEADA")
    if direct_text(tz, zones).strip(" \t\r\n;"):
        errors.append("THERMAL_ZONES_TEXTO_SOLTO")
    if not zones:
        errors.append("THERMAL_ZONES_VAZIO")

    # Definicoes de label no arquivo inteiro (alvo de cooling-device
    # tem que existir uma unica vez e declarar #cooling-cells).
    label_defs = {}
    for m in re.finditer(r"(?<![\w-])([\w-]+)\s*:\s*[\w@,.-]+\s*\{",
                         dts):
        body, _end = block(dts, m.end() - 1)
        label_defs.setdefault(m.group(1), []).append(body or "")

    seen_chan, seen_zone, seen_zlabel = {}, set(), set()
    zone_trip_labels = set()
    cooling_labels = set()
    n_maps = 0
    for zlabel, zname, zbody, _s, _e in zones:
        if zname in seen_zone:
            errors.append(f"ZONA_DUPLICADA:{zname}")
        seen_zone.add(zname)
        if zlabel:
            if zlabel in seen_zlabel:
                errors.append(f"ZONA_LABEL_DUPLICADO:{zlabel}")
            seen_zlabel.add(zlabel)
            zone_trip_labels.add(zlabel)
        zkids, z_unbal = children(zbody)
        if z_unbal:
            errors.append(f"{zname}:DESBALANCEADO")
        zprops = check_props(zname, direct_text(zbody, zkids),
                             ZONE_PROPS, {"status", "thermal-sensors"},
                             errors)
        if zprops.get("status") not in (None, '"disabled"'):
            errors.append(f"{zname}:STATUS_NAO_DISABLED:"
                          f"{zprops.get('status')}")
        for pname in ("polling-delay", "polling-delay-passive",
                      "sustainable-power"):
            if pname in zprops and cell_int(zprops[pname]) is None:
                errors.append(f"{zname}:{pname}_INVALIDO")
        if "thermal-governor" in zprops:
            gov = re.fullmatch(r'"(\w+)"',
                               zprops["thermal-governor"])
            if not gov or gov.group(1) not in GOVERNORS:
                errors.append(f"{zname}:GOVERNOR_INVALIDO")
        if "coefficients" in zprops and not re.fullmatch(
                rf"<\s*{INT}(?:\s+{INT})*\s*>",
                zprops["coefficients"]):
            errors.append(f"{zname}:COEFFICIENTS_INVALIDO")
        sm = re.fullmatch(r"<&lvts\s+(\d+)>",
                          zprops.get("thermal-sensors", ""))
        if "thermal-sensors" in zprops and not sm:
            errors.append(f"{zname}:THERMAL_SENSORS_FORMA:"
                          f"{zprops['thermal-sensors']}")
        elif sm:
            chan = int(sm.group(1))
            if chan > LVTS_CHANNEL_MAX:
                errors.append(f"{zname}:CANAL_LVTS_FORA_0_"
                              f"{LVTS_CHANNEL_MAX}:{chan}")
            elif chan in seen_chan:
                errors.append(f"{zname}:CANAL_LVTS_DUPLICADO:{chan}"
                              f"={seen_chan[chan]}")
            else:
                seen_chan[chan] = zname

        for _cl, cname, _cb, _cs, _ce in zkids:
            if cname not in ("trips", "cooling-maps"):
                errors.append(f"{zname}:FILHO_DESCONHECIDO:{cname}")
        trips_blk = [c for c in zkids if c[1] == "trips"]
        maps_blk = [c for c in zkids if c[1] == "cooling-maps"]
        if len(trips_blk) != 1:
            errors.append(f"{zname}:TRIPS_BLOCOS!={len(trips_blk)}")
        if len(maps_blk) > 1:
            errors.append(f"{zname}:COOLING_MAPS_BLOCOS!="
                          f"{len(maps_blk)}")

        trip_labels, temps = {}, []
        if len(trips_blk) == 1:
            tkids, t_unbal = children(trips_blk[0][2])
            if t_unbal:
                errors.append(f"{zname}/trips:DESBALANCEADO")
            if direct_text(trips_blk[0][2], tkids).strip(" \t\r\n;"):
                errors.append(f"{zname}/trips:TEXTO_SOLTO")
            seen_tname = set()
            for tlabel, tname, tbody, _ts, _te in tkids:
                tag = f"{zname}/{tname}"
                if tname in seen_tname:
                    errors.append(f"{tag}:TRIP_DUPLICADO")
                seen_tname.add(tname)
                if tlabel:
                    if tlabel in trip_labels:
                        errors.append(f"{tag}:TRIP_LABEL_DUPLICADO:"
                                      f"{tlabel}")
                    trip_labels[tlabel] = tname
                    zone_trip_labels.add(tlabel)
                tk, tk_unbal = children(tbody)
                if tk_unbal or tk:
                    errors.append(f"{tag}:FILHO_EM_TRIP")
                tprops = check_props(tag, direct_text(tbody, tk),
                                     TRIP_PROPS, TRIP_PROPS, errors)
                t = cell_int(tprops.get("temperature"))
                h = cell_int(tprops.get("hysteresis"))
                ty = re.fullmatch(r'"(\w+)"', tprops.get("type", ""))
                if t is None or h is None or not ty:
                    if TRIP_PROPS <= set(tprops):
                        errors.append(f"{tag}:TRIP_CAMPOS_FORMA")
                    continue
                if ty.group(1) not in TRIP_TYPES:
                    errors.append(f"{tag}:TYPE_INVALIDO:{ty.group(1)}")
                if not 0 < h < t:
                    errors.append(f"{tag}:HISTERESIS_FORA temp={t}"
                                  f" hyst={h}")
                temps.append((t, ty.group(1), tname))
        if not temps:
            errors.append(f"{zname}:SEM_TRIP_VALIDO")
        else:
            vals = [t for t, _ty, _n in temps]
            if vals != sorted(vals) or len(set(vals)) != len(vals):
                errors.append(f"{zname}:TRIPS_NAO_MONOTONICOS:{vals}")
            crit = [t for t, ty, _n in temps if ty == "critical"]
            if len(crit) > 1 or (crit and crit[0] != max(vals)):
                errors.append(f"{zname}:CRITICAL_NAO_E_MAIOR:{temps}")

        seen_map = set()
        for _ml, _mn, mbody, _ms, _me in maps_blk:
            mkids, m_unbal = children(mbody)
            if m_unbal:
                errors.append(f"{zname}/cooling-maps:DESBALANCEADO")
            if direct_text(mbody, mkids).strip(" \t\r\n;"):
                errors.append(f"{zname}/cooling-maps:TEXTO_SOLTO")
            if not mkids:
                errors.append(f"{zname}:COOLING_MAPS_VAZIO")
            for _cl, cname, cbody, _cs, _ce in mkids:
                n_maps += 1
                tag = f"{zname}/{cname}"
                if cname in seen_map:
                    errors.append(f"{tag}:MAP_DUPLICADO")
                seen_map.add(cname)
                ck, ck_unbal = children(cbody)
                if ck_unbal or ck:
                    errors.append(f"{tag}:FILHO_EM_MAP")
                mprops = check_props(tag, direct_text(cbody, ck),
                                     MAP_PROPS, MAP_PROPS, errors)
                tref = re.fullmatch(r"<&([\w-]+)>",
                                    mprops.get("trip", ""))
                if "trip" in mprops and not tref:
                    errors.append(f"{tag}:TRIP_REF_FORMA:"
                                  f"{mprops['trip']}")
                elif tref and tref.group(1) not in trip_labels:
                    errors.append(
                        f"{tag}:TRIP_REF_PENDURADA_OU_OUTRA_ZONA:"
                        f"&{tref.group(1)}")
                dev = re.fullmatch(
                    rf"<&([\w-]+)((?:\s+{INT})*)\s*>",
                    mprops.get("cooling-device", ""))
                if "cooling-device" in mprops and not dev:
                    errors.append(f"{tag}:COOLING_DEVICE_FORMA:"
                                  f"{mprops['cooling-device']}")
                elif dev:
                    cooling_labels.add(dev.group(1))
                    cells = [int(v, 0)
                             for v in dev.group(2).split()]
                    defs = label_defs.get(dev.group(1), [])
                    if len(defs) != 1:
                        errors.append(
                            f"{tag}:COOLING_DEVICE_PENDURADO_OU_"
                            f"DUPLICADO:&{dev.group(1)}:{len(defs)}")
                    else:
                        dk, _du = children(defs[0])
                        dprops, _db = parse_props(
                            direct_text(defs[0], dk))
                        ncells = cell_int(
                            dprops.get("#cooling-cells"))
                        if ncells is None:
                            errors.append(
                                f"{tag}:COOLING_DEVICE_SEM_"
                                f"#COOLING-CELLS:&{dev.group(1)}")
                        elif len(cells) != ncells:
                            errors.append(
                                f"{tag}:COOLING_DEVICE_CELULAS "
                                f"{len(cells)}!={ncells}")
                        elif ncells == 2 and cells[1] != 0xFFFFFFFF \
                                and cells[0] > cells[1]:
                            errors.append(
                                f"{tag}:COOLING_DEVICE_NIVEL_"
                                f"INVERTIDO:{cells}")
                contrib = cell_int(mprops.get("contribution"))
                if "contribution" in mprops and (
                        contrib is None or not 0 <= contrib <= 100):
                    errors.append(
                        f"{tag}:CONTRIBUTION_FORA_0_100:{contrib}")
                lo = cell_int(mprops.get("cooling-min-level"))
                hi = cell_int(mprops.get("cooling-max-level"))
                if ("cooling-min-level" in mprops and lo is None) or \
                        ("cooling-max-level" in mprops and hi is None):
                    errors.append(f"{tag}:LEVEL_FORMA")
                elif lo is not None and hi is not None \
                        and hi != 0xFFFFFFFF and lo > hi:
                    errors.append(f"{tag}:LEVEL_INVERTIDO min={lo}"
                                  f" max={hi}")

    # Override &label { ... } fora da zona reescreveria zona/trip
    # (ou as #cooling-cells do cooling-device validado) sem
    # passar por aqui: contrabando, reprova.
    validated = zone_trip_labels | cooling_labels
    for label in sorted(validated):
        if re.search(rf"&{re.escape(label)}\s*\{{", dts):
            errors.append(f"OVERRIDE_LABEL:&{label}")
    # Formas equivalentes que nao usam &label {: path-ref para
    # /thermal-zones ou descendente (flip de zona, zona nova,
    # trip reescrito), delete mirando thermal e overlay com
    # target/target-path termico. Todas reescrevem o corpo
    # conferido na fusao do dtc.
    for m in re.finditer(r"&\s*\{\s*([^}]*)\}", dts):
        path = m.group(1).strip().lstrip("/")
        if path == "thermal-zones" or \
                path.startswith("thermal-zones/"):
            errors.append(f"OVERRIDE_PATH_THERMAL_ZONES:"
                          f"&{{/{path}}}")
    for m in re.finditer(r"/delete-(?:node|property)/\s*([^;{]*)",
                         dts):
        target = m.group(1).strip()
        if "thermal-zones" in target or any(
                re.search(rf"&{re.escape(label)}(?![\w-])", target)
                for label in validated):
            errors.append(f"DELETE_THERMAL:{target[:60]}")
    if "__overlay__" in dts:
        for m in re.finditer(r"(?<![\w-])target\s*=\s*<&([\w-]+)>",
                             dts):
            if m.group(1) in validated:
                errors.append(f"OVERLAY_TARGET_THERMAL:"
                              f"&{m.group(1)}")
        for m in re.finditer(
                r'target-path\s*=\s*"/?(thermal-zones[^"]*)"', dts):
            errors.append(f"OVERLAY_TARGET_PATH_THERMAL:"
                          f"/{m.group(1)}")

    ok = not errors
    print(json.dumps({"ok": ok, "zones": len(zones),
                      "cooling_maps": n_maps, "errors": errors}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
