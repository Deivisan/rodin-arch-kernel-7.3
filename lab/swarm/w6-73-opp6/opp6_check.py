#!/usr/bin/env python3
"""Checker fail-closed opp6 (intake coleta read-only). Uso: [plano.json]"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from opp6_model import BLOQUEIOS, COMANDOS, CPUS, ENDPOINTS, FONTES, POLICIES, REQUER, TETO

TOP = {"schema","lane","kernel","soc","device","flashable","executar",
 "authorizes","enable_liberado","hw_validado_pct","acoes_permitidas","teto",
 "eixo","endpoints_mhz","fonte_endpoints","tensao_por_opp","coleta",
 "amostras","admissao","bloqueios","fontes"}
ERR = []
def err(m): ERR.append(m)
def is_bool(v): return type(v) is bool
def is_int(v): return type(v) is int
def exact_keys(obj, keys, where):
    if not isinstance(obj, dict): err(f"{where}: nao-objeto"); return False
    if set(obj) != keys: err(f"{where}: chaves {sorted(set(obj)^keys)}"); return False
    return True
def scan(v, where="raiz"):
    if isinstance(v, str):
        if "/ho"+"me/" in v or re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", v): err(f"{where}: caminho/IP proibido")
        if re.search(r"(?i)(token|senha|password|secret|api[_-]?key)\s*[:=]", v): err(f"{where}: segredo")
        if ">" in v or v.startswith(("echo ", "tee ")): err(f"{where}: escrita shell")
    elif isinstance(v, dict):
        for k, x in v.items(): scan(x, f"{where}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v): scan(x, f"{where}[{i}]")

def check(d):
    ERR.clear()
    if not exact_keys(d, TOP, "topo"): return ERR
    scan(d)
    for k, want in [("schema","w6-73-opp6/coleta-intake-v1"),("lane","w6-73-opp6"),
                    ("kernel","7.3"),("soc","MT6899"),("device","rodin"),
                    ("teto",TETO),("eixo","admissao-coleta-readonly-frequencias"),
                    ("fonte_endpoints","hw-6.6-policy-endpoints-nao-prova-7.3")]:
        if d[k] != want: err(f"{k} != {want!r}")
    for k in ("flashable","executar","authorizes","enable_liberado"):
        if not is_bool(d[k]) or d[k] is not False: err(f"{k} deve ser false exato")
    if not is_int(d["hw_validado_pct"]) or d["hw_validado_pct"] != 0: err("hw_validado_pct != 0 int")
    if d["acoes_permitidas"] != []: err("acoes_permitidas != []")
    if d["endpoints_mhz"] != {p: list(ENDPOINTS[p]) for p in POLICIES}:
        err("endpoints_mhz divergem policy0 300-2100/policy4 400-3000/policy7 1000-3250")
    t = d["tensao_por_opp"]
    if exact_keys(t, {"estado","tensao_uv","opp_microvolt",
                      "extrapolacao_permitida","interpolacao_permitida"}, "tensao"):
        if t["estado"] != "lacuna_sem_extrapolar": err("tensao.estado")
        if t["tensao_uv"] is not None or t["opp_microvolt"] is not None:
            err("tensao inventada: lacuna sem extrapolar exige null")
        for k in ("extrapolacao_permitida","interpolacao_permitida"):
            if not is_bool(t[k]) or t[k] is not False: err(f"tensao.{k}")
    c = d["coleta"]
    if exact_keys(c, {"executada","modo","comandos_permitidos",
                      "categorias_proibidas"}, "coleta"):
        if not is_bool(c["executada"]) or c["executada"] is not False: err("coleta.executada")
        if c["modo"] != "read-only": err("coleta.modo")
        if c["comandos_permitidos"] != COMANDOS: err("comandos fora da allowlist cat read-only")
        if c["categorias_proibidas"] != ["escrita-sysfs","governor","setfreq",
                                          "flash","reboot","ufs"]:
            err("categorias_proibidas")
    a = d["admissao"]
    if exact_keys(a, {"requer","frequencia_coletada_prova_tensao",
                      "frequencia_coletada_habilita_enable",
                      "endpoint_66_prova_dvfs_73"}, "admissao"):
        if a["requer"] != REQUER: err("admissao.requer")
        for k in list(a)[1:]:
            if not is_bool(a[k]) or a[k] is not False: err(f"admissao.{k} deve ser false")
    if d["bloqueios"] != BLOQUEIOS: err("bloqueios divergem/ordem")
    if d["fontes"] != FONTES: err("fontes divergem")
    am = d["amostras"]
    if not isinstance(am, list) or len(am) != 3: err("amostras != 3 policies"); return ERR
    for i, p in enumerate(POLICIES):
        s = am[i]
        if not exact_keys(s, {"policy","cpus","frequencias_mhz","proveniencia",
                              "sha256","tensao_uv"}, f"amostra[{p}]"): continue
        if s["policy"] != p: err(f"amostra[{i}].policy != {p}")
        if s["cpus"] != CPUS[p]: err(f"{p}.cpus")
        if s["tensao_uv"] is not None: err(f"{p}.tensao_uv inventada")
        f = s["frequencias_mhz"]
        if not isinstance(f, list) or any(not is_int(x) for x in f):
            err(f"{p}.frequencias nao-int"); continue
        if not f:
            if s["proveniencia"] is not None or s["sha256"] is not None:
                err(f"{p}: proveniencia/sha sem frequencias")
            continue
        # Frequencia so admissivel com coleta read-only comprovavel.
        if s["proveniencia"] != "coleta-hw-readonly-6.6": err(f"{p}: sem proveniencia read-only")
        if not (isinstance(s["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", s["sha256"])):
            err(f"{p}: sha256 invalido")
        lo, hi = ENDPOINTS[p]
        if f != sorted(set(f)): err(f"{p}: duplicada/nao-monotonica")
        if f[0] != lo or f[-1] != hi: err(f"{p}: endpoints exatos nao inclusos")
        if any(x < lo or x > hi for x in f): err(f"{p}: fora dos endpoints")
    return ERR

def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name("plano.json")
    try: data = json.loads(path.read_text())
    except Exception as e: print(f"FAIL leitura: {e}"); return 1
    errs = check(data)
    if errs:
        print("FAIL " + "; ".join(errs)); return 1
    print("PASS opp6 intake read-only HW=0 NAO-FLASHABLE authorizes=false")
    return 0
if __name__ == "__main__": raise SystemExit(main(sys.argv))
