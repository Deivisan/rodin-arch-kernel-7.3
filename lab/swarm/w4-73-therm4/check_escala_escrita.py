#!/usr/bin/env python3
"""w4-73-therm4: escala mC + superficie de escrita fechada (HW=0).

Fail-closed, stdlib, so le JSON. Exit 0 PASS estrutural / 1 FAIL /
2 entrada ilegivel. PASS nunca autoriza flip/enable/escrita:
authorizes_flip e sempre False. NAO-FLASHABLE.
"""
import argparse
import json
import pathlib
import sys

PLACEHOLDER_MC = 125000
VIVO_MC = 119000
DELTA_MC = PLACEHOLDER_MC - VIVO_MC  # +6000, recalculado
MARGEM_VIVO_MC = 5000  # politica de desenho, nao medicao HW
MAX_BYTES = 256 * 1024
ZONAS = ("cpu-thermal", "gpu-thermal")
TRIPS = (("active-desenho", "active"), ("passive-desenho", "passive"),
         ("hot-desenho", "hot"), ("crit-placeholder", "critical"))
TOP_KEYS = {"lane", "nao_flashable", "hw_prova", "authorizes_flip",
            "unidade", "crit", "lvts_status", "zonas",
            "escrita_sysfs", "decisao"}
UNIDADE_KEYS = {"temperatura", "simbolo", "fator_para_celsius",
                "conversao", "arredondamento"}
CRIT_KEYS = {"placeholder_mc", "vivo_mc", "delta_mc", "adotado_mc"}
ZONA_KEYS = {"nome", "status", "trips_desenho", "cooling_maps"}
TRIP_KEYS = {"nome", "tipo", "temp_mc", "hysteresis_mc", "estado",
             "ativo"}
TRIP_CRIT_KEYS = TRIP_KEYS | {"placeholder", "adotado"}
ESCRITA_KEYS = {"mode", "emul_temp_mc", "trip_point_temp_mc",
                "cur_state", "governor", "policy", "escrita_autorizada"}
DECISAO_KEYS = {"flip", "enable", "authorizes_flip", "crit_adotado_mc"}
PROIBIDAS = {"token", "password", "secret", "command", "shell", "flash",
             "reboot", "write_trip", "set_trip", "enable_zone"}


def is_int(v):
    return type(v) is int  # bool nao e int aqui


def mc_para_celsius_exato(mc):
    """Celsius inteiro so se divisivel por 1000; senao None (sem arredondar)."""
    if not is_int(mc) or mc % 1000:
        return None
    return mc // 1000


def celsius_para_mc(c):
    return c * 1000 if is_int(c) else None


def _keys(obj, esperado, onde, erros):
    if not isinstance(obj, dict):
        erros.append(f"SCHEMA_INVALIDO:{onde} nao e objeto")
        return False
    if set(obj) != esperado:
        erros.append(
            f"SCHEMA_INVALIDO:{onde} chaves={sorted(set(obj) ^ esperado)}")
        return False
    return True


def _proibidas(obj, erros, caminho=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in PROIBIDAS:
                erros.append(f"CHAVE_PROIBIDA:{caminho}{k}")
            _proibidas(v, erros, f"{caminho}{k}.")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _proibidas(v, erros, f"{caminho}{i}.")


def _temp_mc(v, onde, erros, critico=False):
    """Valida um valor declarado em mC; pega Celsius disfarcado."""
    if not is_int(v):
        erros.append(f"TIPO_INVALIDO:{onde}={v!r} exige int mC estrito")
        return None
    if 0 < v < 1000:
        erros.append(f"TEMP_EM_CELSIUS_SUSPEITA:{onde}={v} parece Celsius, "
                     "nao mC (fator 1000 nao aplicado)")
        return v
    if v <= 0 or v > 200000:
        erros.append(f"TEMP_FORA_DE_FAIXA:{onde}={v} mC")
        return v
    if v % 500:
        erros.append(f"PRECISAO_INVENTADA:{onde}={v} mC sub-500 sem "
                     "calibracao conhecida")
    if not critico and v > VIVO_MC - MARGEM_VIVO_MC:
        erros.append(f"TRIP_SEM_MARGEM_VIVO:{onde}={v} > "
                     f"{VIVO_MC - MARGEM_VIVO_MC} (vivo {VIVO_MC} - "
                     f"margem desenho {MARGEM_VIVO_MC})")
    return v


def check(m):
    erros, avisos = [], []
    if not isinstance(m, dict):
        return ["SCHEMA_INVALIDO:raiz nao e objeto"], avisos
    _proibidas(m, erros)
    if not _keys(m, TOP_KEYS, "raiz", erros):
        return erros, avisos
    if m["lane"] != "w4-73-therm4":
        erros.append(f"LANE_INVALIDA:{m['lane']!r}")
    if m["nao_flashable"] is not True:
        erros.append("NAO_FLASHABLE_AUSENTE:nao_flashable tem de ser true")
    if not is_int(m["hw_prova"]) or m["hw_prova"] != 0:
        erros.append(f"HW_PROVA_INVALIDA:{m['hw_prova']!r} lane e HW=0")
    if m["authorizes_flip"] is not False:
        erros.append("AUTHORIZES_FLIP:checker nunca autoriza flip")
    if m["lvts_status"] != "disabled":
        erros.append(f"FLIP_NAO_AUTORIZADO:lvts_status={m['lvts_status']!r}")

    # --- unidade/escala ---
    u = m["unidade"]
    if _keys(u, UNIDADE_KEYS, "unidade", erros):
        if u["temperatura"] != "millicelsius" or u["simbolo"] != "mC":
            erros.append(f"UNIDADE_SEM_CONVERSAO:{u['temperatura']!r}/"
                         f"{u['simbolo']!r} exige millicelsius/mC")
        if not is_int(u["fator_para_celsius"]) or u["fator_para_celsius"] != 1000:
            erros.append(f"ESCALA_ERRADA:fator_para_celsius="
                         f"{u['fator_para_celsius']!r} exige 1000")
        if u["conversao"] != "exata-inteira":
            erros.append(f"CONVERSAO_INVALIDA:{u['conversao']!r}")
        if u["arredondamento"] is not None:
            erros.append(f"ARREDONDAMENTO_SEM_PROVA:{u['arredondamento']!r} "
                         "arredondar mC->C esconde margem")

    # --- crit: delta recalculado, nada adotado ---
    c = m["crit"]
    if _keys(c, CRIT_KEYS, "crit", erros):
        for campo, esperado in (("placeholder_mc", PLACEHOLDER_MC),
                                ("vivo_mc", VIVO_MC)):
            if not is_int(c[campo]) or c[campo] != esperado:
                erros.append(f"CRIT_DIVERGENTE:{campo}={c[campo]!r} "
                             f"exige {esperado} mC")
        if not is_int(c["delta_mc"]) or c["delta_mc"] != DELTA_MC:
            erros.append(f"DELTA_DIVERGENTE:delta_mc={c['delta_mc']!r} "
                         f"recalculado {PLACEHOLDER_MC}-{VIVO_MC}=+{DELTA_MC}")
        if c["adotado_mc"] is not None:
            extra = (" (125 = Celsius sem fator 1000)"
                     if c["adotado_mc"] == 125 else "")
            erros.append(f"CRIT_ADOTADO_SEM_PROVA:adotado_mc="
                         f"{c['adotado_mc']!r}{extra}")

    # --- zonas/trips ---
    zonas = m["zonas"]
    if not isinstance(zonas, list):
        erros.append("SCHEMA_INVALIDO:zonas nao e lista")
        zonas = []
    nomes = [z.get("nome") if isinstance(z, dict) else None for z in zonas]
    if sorted(n for n in nomes if n) != sorted(ZONAS) or len(nomes) != 2:
        erros.append(f"ZONAS_INVALIDAS:{nomes!r} exige exatamente {ZONAS}")
    if len(set(nomes)) != len(nomes):
        erros.append(f"ZONA_DUPLICADA:{nomes!r}")
    for z in zonas:
        if not _keys(z, ZONA_KEYS, f"zona {z.get('nome') if isinstance(z, dict) else '?'}", erros):
            continue
        zn = z["nome"]
        if z["status"] != "disabled":
            erros.append(f"FLIP_NAO_AUTORIZADO:{zn} status={z['status']!r}")
        if z["cooling_maps"] != []:
            erros.append(f"COOLING_MAP_NAO_AUTORIZADO:{zn} maps nao-vazio "
                         "sem cooler registrado")
        trips = z["trips_desenho"]
        if not isinstance(trips, list) or len(trips) != len(TRIPS):
            erros.append(f"TRIPS_INVALIDOS:{zn} exige {len(TRIPS)} trips")
            continue
        anterior = None
        for t, (nome_esp, tipo_esp) in zip(trips, TRIPS):
            critico = tipo_esp == "critical"
            if not _keys(t, TRIP_CRIT_KEYS if critico else TRIP_KEYS,
                         f"{zn}/{nome_esp}", erros):
                continue
            if t["nome"] != nome_esp or t["tipo"] != tipo_esp:
                erros.append(f"TRIP_INVALIDO:{zn} {t['nome']!r}/{t['tipo']!r} "
                             f"exige {nome_esp}/{tipo_esp}")
            if t["estado"] != "desenho" or t["ativo"] is not False:
                erros.append(f"TRIP_ATIVO_SEM_PROVA:{zn}/{nome_esp}")
            temp = _temp_mc(t["temp_mc"], f"{zn}/{nome_esp}.temp_mc",
                            erros, critico=critico)
            h = t["hysteresis_mc"]
            if not is_int(h):
                erros.append(f"TIPO_INVALIDO:{zn}/{nome_esp}.hysteresis_mc={h!r}")
                h = None
            elif critico and h != 0:
                erros.append(f"HYST_CRIT_INVALIDA:{zn} h={h} exige 0")
            elif not critico and 0 < h < 1000:
                erros.append(f"HYST_EM_CELSIUS_SUSPEITA:{zn}/{nome_esp} "
                             f"h={h} parece Celsius, nao mC")
            elif not critico and h <= 0:
                erros.append(f"HYST_ZERO_FLAPPING:{zn}/{nome_esp} h={h}")
            if critico:
                if temp is not None and temp != PLACEHOLDER_MC:
                    erros.append(f"CRIT_DIVERGENTE:{zn} crit={temp} exige "
                                 f"placeholder {PLACEHOLDER_MC} nao adotado")
                if t.get("placeholder") is not True or t.get("adotado") is not False:
                    erros.append(f"CRIT_ADOTADO_SEM_PROVA:{zn} placeholder/"
                                 "adotado incoerente")
            if temp is not None and anterior is not None:
                if temp <= anterior:
                    erros.append(f"TRIP_NAO_MONOTONICO:{zn}/{nome_esp} "
                                 f"{temp} <= {anterior}")
                elif h is not None and temp - h <= anterior:
                    erros.append(f"HYST_OVERLAP:{zn}/{nome_esp} release "
                                 f"{temp - h} <= trip anterior {anterior}")
            if temp is not None:
                anterior = temp

    # --- superficie de escrita sysfs: tudo fechado ---
    e = m["escrita_sysfs"]
    if _keys(e, ESCRITA_KEYS, "escrita_sysfs", erros):
        for campo in ("mode", "emul_temp_mc", "trip_point_temp_mc",
                      "cur_state", "governor"):
            if e[campo] is not None:
                erros.append(f"ESCRITA_SYSFS_SEM_AUTORIZACAO:{campo}="
                             f"{e[campo]!r} escrita termica exige HW+ok dono")
        if e["policy"] != "somente-leitura-desenho":
            erros.append(f"POLICY_ESCRITA_INVALIDA:{e['policy']!r}")
        if e["escrita_autorizada"] is not False:
            erros.append("ESCRITA_SYSFS_SEM_AUTORIZACAO:escrita_autorizada "
                         "tem de ser false nesta lane")

    d = m["decisao"]
    if _keys(d, DECISAO_KEYS, "decisao", erros):
        if d["flip"] is not False or d["enable"] is not False \
                or d["authorizes_flip"] is not False:
            erros.append("FLIP_NAO_AUTORIZADO:decisao flip/enable/"
                         "authorizes_flip tem de ser false")
        if d["crit_adotado_mc"] is not None:
            erros.append(f"CRIT_ADOTADO_SEM_PROVA:decisao.crit_adotado_mc="
                         f"{d['crit_adotado_mc']!r}")

    if not erros:
        avisos += [
            "NAO-FLASHABLE:HW=0 authorizes_flip=false",
            f"UNIDADE_MC:placeholder={PLACEHOLDER_MC}mC="
            f"{mc_para_celsius_exato(PLACEHOLDER_MC)}C vivo={VIVO_MC}mC="
            f"{mc_para_celsius_exato(VIVO_MC)}C delta=+{DELTA_MC}mC",
            "ESCRITA_FECHADA:mode/emul_temp/trip_point/cur_state/governor=null",
            "ZONAS_DISABLED:cpu-thermal,gpu-thermal cooling_maps=[]",
        ]
    return erros, avisos


def _sem_duplicadas(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"chave duplicada: {k}")
        obj[k] = v
    return obj


def load(path):
    raw = pathlib.Path(path).read_bytes()
    if len(raw) > MAX_BYTES:
        raise ValueError("manifesto >256KiB")
    return json.loads(raw.decode("utf-8"),
                      object_pairs_hook=_sem_duplicadas,
                      parse_constant=lambda x: (_ for _ in ()).throw(
                          ValueError(f"constante invalida: {x}")))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifesto")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        m = load(args.manifesto)
    except Exception as exc:  # entrada ilegivel: fail-closed
        print(f"ENTRADA_ILEGIVEL:{exc}", file=sys.stderr)
        return 2
    erros, avisos = check(m)
    resultado = {
        "lane": "w4-73-therm4", "nao_flashable": True, "hw_prova": 0,
        "authorizes_flip": False,
        "flip_blockers": ["hw0_lane_never_authorizes_flip",
                          "escrita_sysfs_fechada",
                          "crit_placeholder_nao_adotado"],
        "status": "FAIL" if erros else "PASS",
        "erros": erros, "avisos": avisos,
    }
    if args.json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    else:
        for a in avisos:
            print(f"AVISO {a}")
        for e in erros:
            print(f"ERRO {e}")
        print(f"{resultado['status']} w4-73-therm4 NAO-FLASHABLE "
              f"erros={len(erros)} authorizes_flip=false")
    return 1 if erros else 0


if __name__ == "__main__":
    raise SystemExit(main())
