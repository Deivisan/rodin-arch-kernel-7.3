"""Checker fail-closed do manifesto desenho opp11 (JSON).

Valida invariantes NAO-FLASHABLE/HW=0/authorizes=false, gramatica
declarada = gramatica do parser, endpoints exatos por policy e
tensao por OPP sempre null sem extrapolacao. Tipo exato: bool nao
passa por int, 0/"false" nao passam por bool.
"""
import json
import re
import sys

try:
    from opp11_model import POLICIES, ESTADO_TENSAO, TETO
except ImportError:
    POLICIES = {
        "policy0": {"cpus": (0, 1, 2, 3), "piso_mhz": 300, "teto_mhz": 2100},
        "policy4": {"cpus": (4, 5, 6), "piso_mhz": 400, "teto_mhz": 3000},
        "policy7": {"cpus": (7,), "piso_mhz": 1000, "teto_mhz": 3250},
    }
    ESTADO_TENSAO = "lacuna_sem_extrapolar"
    TETO = "DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO"

TOPO = {"lane", "kernel", "soc", "flashable", "executar", "authorizes",
        "enable_liberado", "hw_validado_pct", "teto", "acoes_permitidas",
        "gramatica", "tensao", "policies", "fontes", "bloqueios"}
GRAMATICA = {"node", "props_tabela",
             "props_opp", "opp_hz_bits", "status_exigido",
             "somente_endpoints", "ordem_crescente_exigida"}
TENSAO = {"estado", "tensao_uv", "opp_microvolt", "interpolar",
          "extrapolar", "vizinho_mais_proximo", "faixa_buck_como_valor"}
BLOQUEIOS = ["tensao-por-opp-sem-fonte-primaria",
             "opp-intermediarios-sem-coleta-hw",
             "parser-desenho-nao-e-prova-de-boot",
             "enable-exige-ok-explicito-externo"]
FONTES = ["docs/swarm/w1-73-opp.md", "docs/swarm/w3-73-opp3.md",
          "docs/swarm/w6-73-opp6.md"]
_PROIBIDO_FONTE = re.compile(r"(^/|~|\.\.|100\.\d|token|secret|senha|password)",
                             re.IGNORECASE)


def _bool_exato(v):
    return type(v) is bool


def check(m):
    erros = []

    def err(codigo):
        erros.append(codigo)

    if type(m) is not dict:
        return ["manifesto_nao_objeto"]
    if set(m) != TOPO:
        err(f"chaves_topo:{sorted(set(m) ^ TOPO)}")
    if m.get("lane") != "w11-73-opp11":
        err("lane")
    if m.get("kernel") != "7.3" or m.get("soc") != "MT6899":
        err("kernel_soc")
    for chave in ("flashable", "executar", "authorizes", "enable_liberado"):
        if not _bool_exato(m.get(chave)) or m.get(chave) is not False:
            err(f"{chave}_nao_false_exato")
    if type(m.get("hw_validado_pct")) is not int or m.get("hw_validado_pct") != 0:
        err("hw_validado_pct_nao_zero_int")
    if m.get("teto") != TETO:
        err("teto")
    if m.get("acoes_permitidas") != []:
        err("acoes_permitidas_nao_vazias")

    g = m.get("gramatica")
    if type(g) is not dict or set(g) != GRAMATICA:
        err("gramatica_chaves")
    else:
        if g.get("node") != "operating-points-v2":
            err("gramatica_node")
        if g.get("props_tabela") != ["compatible", "opp-shared", "status"]:
            err("gramatica_props_tabela")
        if g.get("props_opp") != ["opp-hz"]:
            err("gramatica_props_opp")
        if type(g.get("opp_hz_bits")) is not int or g.get("opp_hz_bits") != 64:
            err("gramatica_bits")
        if g.get("status_exigido") != "disabled":
            err("gramatica_status")
        for chave in ("somente_endpoints", "ordem_crescente_exigida"):
            if g.get(chave) is not True:
                err(f"gramatica_{chave}")

    t = m.get("tensao")
    if type(t) is not dict or set(t) != TENSAO:
        err("tensao_chaves")
    else:
        if t.get("estado") != ESTADO_TENSAO:
            err("tensao_estado")
        if t.get("tensao_uv") is not None or t.get("opp_microvolt") is not None:
            err("tensao_nao_null")
        for chave in ("interpolar", "extrapolar", "vizinho_mais_proximo",
                      "faixa_buck_como_valor"):
            if t.get(chave) is not False:
                err(f"tensao_{chave}_nao_false")

    pols = m.get("policies")
    if type(pols) is not list or len(pols) != len(POLICIES):
        err("policies_quantidade")
    else:
        for entrada, (nome, spec) in zip(pols, POLICIES.items()):
            if type(entrada) is not dict or set(entrada) != {
                    "policy", "cpus", "piso_mhz", "teto_mhz",
                    "opp_intermediarios_mhz", "tensao_uv"}:
                err(f"policy_chaves:{nome}")
                continue
            if entrada.get("policy") != nome:
                err(f"policy_ordem:{nome}")
            if entrada.get("cpus") != list(spec["cpus"]):
                err(f"policy_cpus:{nome}")
            for chave in ("piso_mhz", "teto_mhz"):
                if type(entrada.get(chave)) is not int \
                        or entrada.get(chave) != spec[chave]:
                    err(f"policy_{chave}:{nome}")
            if entrada.get("opp_intermediarios_mhz") != []:
                err(f"policy_intermediarios:{nome}")
            if entrada.get("tensao_uv") is not None:
                err(f"policy_tensao:{nome}")

    if m.get("fontes") != FONTES or any(
            _PROIBIDO_FONTE.search(f) for f in m.get("fontes", [])
            if type(f) is str):
        err("fontes")
    if m.get("bloqueios") != BLOQUEIOS:
        err("bloqueios")
    return erros


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("uso: opp11_checker.py <desenho.json>", file=sys.stderr)
        raise SystemExit(2)
    with open(sys.argv[1], encoding="utf-8") as fh:
        manifesto = json.load(fh)
    erros = check(manifesto)
    if erros:
        print("REJEITADO " + ",".join(erros), file=sys.stderr)
        raise SystemExit(1)
    print("OK desenho opp11 tensao_uv=null authorizes=false hw=0")
