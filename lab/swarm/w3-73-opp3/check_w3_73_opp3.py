#!/usr/bin/env python3
"""w3-73-opp3: dono unico cpufreq MT6899 (7.3) antes de enable.

Offline, fail-closed, NAO-FLASHABLE, HW validado=0. Dupla rota compilada
(CPUFREQ_DT=y + ARM_MEDIATEK_CPUFREQ_HW=m, 0061) com nos disabled (0051)
nao prova dono capaz de probe: habilitar qualquer rota nesta lane e erro.
Tensao por OPP e lacuna (LUT CSRAM/MCUPM + SVS/MT6319); extrapolar proibido.
Nao le HW/MMIO/sysfs. Teto: DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO.
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = {"lane","kernel","soc","flashable","executar","authorizes",
       "hw_validado_pct","teto","dono_declarado","enable_liberado",
       "acoes_permitidas","clusters","rotas","gates","bloqueios","fontes"}
CLUSTERS = [(0,"little",[0,1,2,3],2100),(4,"big",[4,5,6],3000),
            (7,"prime",[7],3250)]
ROTAS = {"cpufreq-dt":"CONFIG_CPUFREQ_DT=y",
         "cpufreq-hw":"CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m"}
# HW dispensa tensao/OPP (LUT+SVS aplicam); DT exige tensao com fonte.
GATES_DONO = {
 "cpufreq-hw":{"lut_csram_scp_mcupm","svs","mt6319_cpu_supply",
               "lvts_cooling","dono_unico_cpufreq"},
 "cpufreq-dt":{"tensao_por_opp_com_fonte","mt6319_cpu_supply",
               "lvts_cooling","dono_unico_cpufreq"}}
GATES = set().union(*GATES_DONO.values())
BLOQUEIOS = ["dono_unico_nao_declarado","lut_csram_mcupm_nao_provada",
 "svs_mt6319_sem_cpu_supply","lvts_cooling_ausente",
 "tensao_por_opp_lacuna","opp_intermediarios_sem_coleta_hw"]
FONTES = ["docs/linux-7.3-stage16/patches/0050-cpufreq-mediatek-cpufreq-hw",
          "docs/linux-7.3-stage16/patches/0051-arm64-dts-mt6899-rodin-opp",
          "docs/linux-7.3-stage16/patches/0061-arm64-configs-rodin_73_defconfig",
          "docs/arch1-cpufreq-route-and-autoload.md"]

def _bool(v): return type(v) is bool
def _int(v): return type(v) is int  # bool/float rejeitados

def check(p):
    e = []
    if not isinstance(p, dict): return ["topo nao e objeto"]
    if set(p) != TOP: e.append(f"chaves topo != allowlist: {sorted(set(p)^TOP)}")
    for k, want in [("lane","w3-73-opp3"),("kernel","7.3"),("soc","mt6899-rodin"),
                    ("teto","DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO")]:
        if p.get(k) != want: e.append(f"{k} != {want!r}")
    for k in ("flashable","executar","authorizes","enable_liberado"):
        if not _bool(p.get(k)) or p[k] is not False:
            e.append(f"{k} deve ser false exato (NAO-FLASHABLE)")
    if not _int(p.get("hw_validado_pct")) or p["hw_validado_pct"] != 0:
        e.append("hw_validado_pct deve ser int 0 exato")
    if p.get("dono_declarado") is not None:
        e.append("dono_declarado deve ser null: nenhum dono provado hoje")
    if p.get("acoes_permitidas") != []: e.append("acoes_permitidas deve ser []")
    # clusters: conjunto/ordem/tetos exatos, tensao lacuna, sem inventar OPP
    cl = p.get("clusters")
    if not isinstance(cl, list) or len(cl) != 3:
        e.append("clusters deve ter exatamente 3"); cl = cl if isinstance(cl,list) else []
    for c, (pol,nome,cpus,teto) in zip(cl, CLUSTERS):
        if not isinstance(c,dict) or set(c) != {"policy","nome","cpus","teto_mhz",
                "tensao_uv","tensao_estado","opp_microvolt","opp_intermediarios_mhz"}:
            e.append(f"cluster {nome}: chaves divergem"); continue
        if not _int(c["policy"]) or c["policy"] != pol: e.append(f"{nome}: policy")
        if c["nome"] != nome or c["cpus"] != cpus: e.append(f"{nome}: nome/cpus")
        if not _int(c["teto_mhz"]) or c["teto_mhz"] != teto: e.append(f"{nome}: teto_mhz")
        if c["tensao_uv"] is not None or c["opp_microvolt"] is not None:
            e.append(f"{nome}: tensao/opp-microvolt inventado (lacuna)")
        if c["tensao_estado"] != "lacuna_sem_extrapolar":
            e.append(f"{nome}: tensao_estado")
        if c["opp_intermediarios_mhz"] != []:
            e.append(f"{nome}: OPP intermediario inventado sem coleta HW")
    # rotas: dupla rota compilada, nenhuma habilitada/capaz de probe
    rotas = p.get("rotas")
    if not isinstance(rotas,list) or [r.get("id") for r in rotas if isinstance(r,dict)] != sorted(ROTAS):
        e.append("rotas deve ser exatamente [cpufreq-dt, cpufreq-hw]"); rotas = rotas if isinstance(rotas,list) else []
    for r in rotas:
        if not isinstance(r,dict) or set(r) != {"id","config","habilitar","capaz_probe_hoje"}:
            e.append("rota: chaves divergem"); continue
        if r["config"] != ROTAS.get(r["id"]): e.append(f"{r['id']}: config 0061")
        for k in ("habilitar","capaz_probe_hoje"):
            if not _bool(r[k]) or r[k] is not False:
                e.append(f"{r['id']}: {k} deve ser false (dono duplo/sem gate)")
    # gates: conjunto exato, nenhum provado, donos exatos, sem evidencia falsa
    gates = p.get("gates")
    if not isinstance(gates,list): e.append("gates nao e lista"); gates = []
    ids = [g.get("id") for g in gates if isinstance(g,dict)]
    if len(ids) != len(set(ids)) or set(ids) != GATES:
        e.append(f"gates != conjunto exato: {sorted(set(ids)^GATES)}")
    for g in gates:
        if not isinstance(g,dict) or set(g) != {"id","provado","evidencia","donos"}:
            e.append("gate: chaves divergem"); continue
        if not _bool(g["provado"]) or g["provado"] is not False:
            e.append(f"gate {g['id']}: provado sem prova nesta lane")
        if g["evidencia"] is not None: e.append(f"gate {g['id']}: evidencia inventada")
        want = sorted(d for d,gs in GATES_DONO.items() if g["id"] in gs)
        if g["donos"] != want: e.append(f"gate {g['id']}: donos != {want}")
    if p.get("bloqueios") != BLOQUEIOS: e.append("bloqueios divergem da ordem travada")
    f = p.get("fontes")
    if f != FONTES: e.append("fontes divergem da allowlist")
    for s in f if isinstance(f,list) else []:
        if not isinstance(s,str) or s.startswith(("/","~")) or ".." in s \
           or any(x in s.lower() for x in ("secret","token",".env","password")):
            e.append(f"fonte proibida: {s!r}")
    return e

def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else HERE / "plano.json"
    try: plano = json.loads(path.read_text())
    except Exception as exc: print(f"FAIL leitura: {exc}"); return 2
    erros = check(plano)
    if erros:
        print("FAIL " + "; ".join(erros)); return 1
    print("PASS w3-73-opp3 NAO-FLASHABLE dono=null enable=false gates=6 abertos")
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
