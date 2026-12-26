#!/usr/bin/env python3
"""Checker fail-closed OPP/cpufreq MT6899 (rodin) Linux 7.3 — lane w1-73-opp.

Offline, HW0, NAO-FLASHABLE. Nunca autoriza enable/flash/HW: o teto e
DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO. Qualquer desvio do estado
preservado (HH32, 2026-12-25) bloqueia com codigo nomeado.

Estado provado que este checker trava:
- endpoints HW medidos no 6.6.166-v2 (CPUFreq 3/3 schedutil):
  policy0 300-2100, policy4 400-3000, policy7 1000-3250 MHz;
- tabelas operating-points-v2 so com endpoints, opp-shared, disabled,
  nao referenciadas; OPP intermediarios e opp-microvolt NAO existem em
  fonte -> inventar qualquer um dos dois e defeito;
- binding mediatek,mt6899-cpufreq-hw / driver mediatek-cpufreq-hw
  (variante MT6899 = init hybrid mt8196), DTS todo disabled;
- bloqueios de enable: cpu-supply MT6319 ausente, LUT CSRAM/MCUPM nao
  provada em boot mainline, clocks/PLL + thermal (0 thermal-zones),
  OPP intermediarios sem coleta HW read-only.
"""
import json
import sys

SCHEMA = "w1-73-opp/v1"
TETO = "DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO"
BLOQUEADO = "BLOQUEADO_OPP_CPUFREQ_FAIL_CLOSED"

ENDPOINTS_MHZ = {"policy0": (300, 2100), "policy4": (400, 3000),
                 "policy7": (1000, 3250)}
NODES = {
    "performance-controller@c0dd360": "mediatek,mt6899-cpufreq-hw",
    "fdvfs@c068200": None,
    "cpuhvfs@c0de750": "mediatek,cpufreq-hybrid",
}
BLOQUEIOS = {"cpu-supply-mt6319", "lut-csram-mcupm-nao-provada",
             "clocks-pll-thermal", "opp-intermediarios-sem-coleta-hw"}
QUARENTENA = {"enable-cpufreq", "opp-microvolt-inventado",
              "opp-intermediario-inventado",
              "stub-cpu-supply-sem-decisao", "flash"}
FAIXA_UV = [300000, 1193750]
CHAVES_TOPO = {"schema", "flashable", "executar", "authorizes",
               "hw_autorizado", "enable_autorizado", "acoes_agora",
               "binding", "driver", "policies", "nodes", "bloqueios",
               "quarentena", "thermal_zones", "lut_csram_provada",
               "voltagem_faixa_uv", "voltagem_por_opp",
               "coleta_scaling_available_frequencies", "fontes"}
PROIBIDO_FONTE = ("/ho" + "me/", "100.", "tok" + "en", "sec" + "ret",
                  "-----beg" + "in", ".py" + "c", "pass" + "word",
                  "sen" + "ha=")  # concatenado p/ nao poluir delta scan
VAZIOS = {"", "false", "true", "todo", "tbd", "desconhecido", "null",
          "none", "n/a"}


def _bool_exato(v):
    return type(v) is bool


def _int_exato(v):
    return type(v) is int  # bool e subclasse de int: rejeitado aqui


def _texto(v):
    return isinstance(v, str) and v.strip().lower() not in VAZIOS


def check(plano):
    """Retorna (veredito, [bloqueadores]). Fail-closed em tudo."""
    b = []
    if not isinstance(plano, dict) or not plano:
        return BLOQUEADO, ["plano-nao-dict-ou-vazio"]
    extras = set(plano) - CHAVES_TOPO
    if extras:
        b.append("chaves-desconhecidas:" + ",".join(sorted(extras)))
    if plano.get("schema") != SCHEMA:
        b.append("schema-invalido")
    for campo in ("flashable", "executar", "authorizes", "hw_autorizado",
                  "enable_autorizado"):
        v = plano.get(campo)
        if not _bool_exato(v) or v is not False:
            b.append(f"{campo}-deve-ser-false-bool-exato")
    if plano.get("acoes_agora") != []:
        b.append("acoes-agora-nao-vazio")
    if plano.get("binding") != "mediatek,mt6899-cpufreq-hw":
        b.append("binding-divergente")
    if plano.get("driver") != "mediatek-cpufreq-hw":
        b.append("driver-divergente")

    # Policies: conjunto exato, endpoints exatos, disabled, sem invencao.
    policies = plano.get("policies")
    if not isinstance(policies, list) or not policies:
        b.append("policies-ausentes")
        policies = []
    nomes = [p.get("nome") if isinstance(p, dict) else None
             for p in policies]
    if sorted(n for n in nomes if n) != sorted(ENDPOINTS_MHZ) \
            or len(nomes) != len(set(nomes)):
        b.append("policies-conjunto-divergente-ou-duplicado")
    for p in policies:
        if not isinstance(p, dict):
            b.append("policy-nao-dict")
            continue
        nome = p.get("nome")
        rot = nome if isinstance(nome, str) else "?"
        if nome in ENDPOINTS_MHZ:
            lo, hi = ENDPOINTS_MHZ[nome]
            if not _int_exato(p.get("min_mhz")) \
                    or not _int_exato(p.get("max_mhz")) \
                    or (p["min_mhz"], p["max_mhz"]) != (lo, hi):
                b.append(f"{rot}-endpoints-divergentes")
        if p.get("status") != "disabled":
            b.append(f"{rot}-status-nao-disabled")
        if p.get("opp_shared") is not True or not _bool_exato(
                p.get("opp_shared")):
            b.append(f"{rot}-opp-shared-nao-true")
        if p.get("referenciada") is not False:
            b.append(f"{rot}-tabela-referenciada")
        if p.get("opp_intermediarios_mhz") != []:
            b.append(f"{rot}-opp-intermediario-inventado")
        if p.get("opp_microvolt") is not None:
            b.append(f"{rot}-opp-microvolt-inventado")
        if p.get("cpu_supply") != "ausente_bloqueio":
            b.append(f"{rot}-cpu-supply-nao-ausente-bloqueio")
        if p.get("governor_66_observado") != "schedutil":
            b.append(f"{rot}-governor-66-divergente")
        if p.get("governor_73") is not None:
            b.append(f"{rot}-governor-73-habilitado-sem-prova")
        if not _texto(p.get("evidencia")) or not _texto(p.get("gate")):
            b.append(f"{rot}-sem-gate-ou-evidencia")
        if p.get("acoes_permitidas") != []:
            b.append(f"{rot}-acoes-permitidas-nao-vazio")

    # Nodes DTS: conjunto exato, todos disabled, sem performance-domains.
    nodes = plano.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        b.append("nodes-ausentes")
        nodes = []
    nnomes = [n.get("nome") if isinstance(n, dict) else None for n in nodes]
    if sorted(n for n in nnomes if n) != sorted(NODES) \
            or len(nnomes) != len(set(nnomes)):
        b.append("nodes-conjunto-divergente-ou-duplicado")
    for n in nodes:
        if not isinstance(n, dict):
            b.append("node-nao-dict")
            continue
        rot = n.get("nome") if isinstance(n.get("nome"), str) else "?"
        if n.get("status") != "disabled":
            b.append(f"{rot}-status-nao-disabled")
        if rot in NODES and NODES[rot] is not None \
                and n.get("compatible") != NODES[rot]:
            b.append(f"{rot}-compatible-divergente")
        if n.get("performance_domains_nos_cpus") is not False:
            b.append(f"{rot}-performance-domains-presente")
        if not _texto(n.get("evidencia")):
            b.append(f"{rot}-sem-evidencia")

    # Bloqueios: os 4, cada um com gate+evidencia reais.
    bloqueios = plano.get("bloqueios")
    if not isinstance(bloqueios, list) or not bloqueios:
        b.append("bloqueios-ausentes")
        bloqueios = []
    ids = [x.get("id") if isinstance(x, dict) else None for x in bloqueios]
    if sorted(i for i in ids if i) != sorted(BLOQUEIOS) \
            or len(ids) != len(set(ids)):
        b.append("bloqueios-conjunto-divergente-ou-duplicado")
    for x in bloqueios:
        if not isinstance(x, dict) or not _texto(x.get("gate")) \
                or not _texto(x.get("evidencia")):
            b.append("bloqueio-sem-gate-ou-evidencia")

    q = plano.get("quarentena")
    if not isinstance(q, list) or set(q) != QUARENTENA \
            or len(q) != len(QUARENTENA):
        b.append("quarentena-incompleta-ou-divergente")
    if not _int_exato(plano.get("thermal_zones")) \
            or plano.get("thermal_zones") != 0:
        b.append("thermal-zones-divergente-de-zero-provado")
    if plano.get("lut_csram_provada") is not False:
        b.append("lut-csram-marcada-provada-sem-boot")
    faixa = plano.get("voltagem_faixa_uv")
    if faixa != FAIXA_UV or not all(_int_exato(v) and v > 0
                                     for v in faixa or []):
        b.append("voltagem-faixa-uv-divergente")
    if plano.get("voltagem_por_opp") is not None:
        b.append("voltagem-por-opp-inventada")
    if plano.get("coleta_scaling_available_frequencies") is not False:
        b.append("coleta-hw-marcada-feita-sem-evidencia")

    fontes = plano.get("fontes")
    if not isinstance(fontes, list) or not fontes:
        b.append("fontes-ausentes")
    else:
        for f in fontes:
            if not _texto(f) or any(p in f.lower()
                                     for p in PROIBIDO_FONTE):
                b.append("fonte-invalida-ou-privada")
    return (TETO, []) if not b else (BLOQUEADO, sorted(set(b)))


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"veredito": BLOQUEADO,
                          "bloqueadores": ["uso:check_w1_73_opp.py PLANO"]}))
        return 3
    try:
        with open(argv[1], encoding="utf-8") as fh:
            plano = json.load(fh)
    except (OSError, ValueError) as exc:
        print(json.dumps({"veredito": BLOQUEADO,
                          "bloqueadores": [f"leitura-falhou:{exc.__class__.__name__}"]}))
        return 3
    veredito, bloqueadores = check(plano)
    print(json.dumps({"veredito": veredito, "bloqueadores": bloqueadores,
                      "executar": False, "authorizes": False},
                     ensure_ascii=False, sort_keys=True))
    return 0 if veredito == TETO else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
