"""Checker fail-closed gates8: custodia temporal da evidencia G0-G5.

Qualquer duvida bloqueia (exit 1). Mesmo cadeia sintetica perfeita nao
promove gate: estado real unico e nao-cumprido, authorizes=false, HW=0.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gates8_policy import (  # noqa: E402
    CONTRABANDO, DEVICE, ENTRADA_KEYS, ESTADO_UNICO, EXEMPLO_KEYS,
    GATE_IDS, GATE_KEYS, GENESIS, KERNEL, LANE, POLITICA_KEYS, PROIBIDOS,
    TETO, TOP_KEYS, classificar_frescor, elo_sha256, norm, parse_ts,
)

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _int_exato(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _sha_ok(v, rx):
    return (isinstance(v, str) and bool(rx.match(v))
            and len(set(v)) > 1)  # placeholder repetido reprova


def _texto_limpo(v):
    return (isinstance(v, str) and bool(v.strip())
            and not any(t in norm(v) for t in CONTRABANDO))


def _check_cadeia(ex, politica, revogados, b):
    if not isinstance(ex, dict) or set(ex) != EXEMPLO_KEYS:
        b.append("exemplos-chaves")
        return
    avaliado = parse_ts(ex.get("avaliado_em"))
    if avaliado is None:
        b.append("avaliado-em-invalido")
    commit = ex.get("commit_sha")
    if not _sha_ok(commit, HEX40):
        b.append("commit-invalido-ou-placeholder")
    entradas = ex.get("entradas")
    if not isinstance(entradas, list) or len(entradas) < 3:
        b.append("cadeia-curta")
        return
    anterior, ultimo_ts = GENESIS, None
    nonces, evidencias, gates_vistos = set(), set(), []
    for i, e in enumerate(entradas):
        if not isinstance(e, dict) or set(e) != ENTRADA_KEYS:
            b.append(f"entrada-{i}-chaves")
            continue
        gate = e.get("gate")
        gates_vistos.append(gate)
        if i >= len(GATE_IDS) or gate != GATE_IDS[i]:
            b.append(f"entrada-{i}-gate-fora-de-sequencia")
        ev, nonce = e.get("evidencia_sha256"), e.get("nonce")
        if not _sha_ok(ev, HEX64):
            b.append(f"entrada-{i}-evidencia-invalida")
        elif ev in evidencias:
            b.append(f"entrada-{i}-evidencia-reusada")
        elif ev in revogados:
            b.append(f"entrada-{i}-evidencia-revogada")
        evidencias.add(ev)
        if not isinstance(nonce, str) or not nonce.strip():
            b.append(f"entrada-{i}-nonce-vazio")
        elif nonce in nonces:
            b.append(f"entrada-{i}-nonce-replay")
        nonces.add(nonce)
        if e.get("anterior_sha256") != anterior:
            b.append(f"entrada-{i}-anterior-quebrado")
        esperado = None
        if all(isinstance(e.get(k), str) for k in ENTRADA_KEYS) \
                and isinstance(commit, str):
            esperado = elo_sha256(e["anterior_sha256"], gate, commit, ev,
                                  e["registrado_em"], nonce)
        if esperado is None or e.get("elo_sha256") != esperado:
            b.append(f"entrada-{i}-elo-diverge")
        anterior = e.get("elo_sha256")
        ts = parse_ts(e.get("registrado_em"))
        if ts is None:
            b.append(f"entrada-{i}-ts-invalido")
        else:
            if ultimo_ts is not None and ts < ultimo_ts:
                b.append(f"entrada-{i}-ts-fora-de-ordem")
            ultimo_ts = ts
            if avaliado is not None and _int_exato(
                    politica.get("validade_horas")) and _int_exato(
                    politica.get("tolerancia_futuro_s")):
                frescor = classificar_frescor(
                    ts, avaliado, politica["validade_horas"],
                    politica["tolerancia_futuro_s"])
                if frescor != "fresca":
                    b.append(f"entrada-{i}-evidencia-{frescor}")
    if len(gates_vistos) != len(set(gates_vistos)):
        b.append("cadeia-gate-duplicado")


def check(plan):
    """Retorna lista ordenada de bloqueadores; vazia = teto bloqueado ok."""
    b = []
    if not isinstance(plan, dict):
        return ["nao-dict"]
    if set(plan) != TOP_KEYS:
        b.append("topo-chaves")
    if plan.get("lane") != LANE:
        b.append("lane-errada")
    if plan.get("kernel") != KERNEL:
        b.append("kernel-errado")
    if plan.get("device") != DEVICE:
        b.append("device-errado")
    for campo in ("flashable", "authorizes", "executar"):
        if plan.get(campo) is not False:
            b.append(f"{campo}-nao-false-exato")
    if not _int_exato(plan.get("hw")) or plan.get("hw") != 0:
        b.append("hw-nao-zero")
    if plan.get("veredito") != TETO:
        b.append("veredito-promovido-ou-errado")
    if plan.get("acoes_agora") != []:
        b.append("acoes-agora-nao-vazio")
    if plan.get("gates_cumpridos") != []:
        b.append("gates-cumpridos-nao-vazio")
    proibidos = plan.get("proibidos")
    if proibidos != sorted(PROIBIDOS):
        b.append("proibidos-diverge")

    politica = plan.get("politica")
    if not isinstance(politica, dict) or set(politica) != POLITICA_KEYS:
        b.append("politica-chaves")
        politica = {}
    validade = politica.get("validade_horas")
    if not _int_exato(validade) or not 1 <= validade <= 168:
        b.append("validade-horas-invalida")
    tolerancia = politica.get("tolerancia_futuro_s")
    if not _int_exato(tolerancia) or not 0 <= tolerancia <= 300:
        b.append("tolerancia-futuro-invalida")
    for campo in ("exige_cadeia", "exige_nonce_unico", "exige_mesmo_commit"):
        if politica.get(campo) is not True:
            b.append(f"{campo}-nao-true-exato")
    for campo in ("aplicado", "medido"):
        if politica.get(campo) is not False:
            b.append(f"politica-{campo}-nao-false-exato")

    gates = plan.get("gates")
    if not isinstance(gates, list) or len(gates) != len(GATE_IDS):
        b.append("gates-quantidade")
        gates = gates if isinstance(gates, list) else []
    for i, g in enumerate(gates):
        if not isinstance(g, dict) or set(g) != GATE_KEYS:
            b.append(f"gate-{i}-chaves")
            continue
        if g.get("gate") != GATE_IDS[i]:
            b.append(f"gate-{i}-id-fora-de-sequencia")
        if g.get("estado") != ESTADO_UNICO:
            b.append(f"gate-{i}-promovido")
        # Sem evidencia real inventada: nao-cumprido nao carrega prova.
        for campo in ("evidencia_sha256", "registrado_em", "nonce"):
            if g.get(campo) is not None:
                b.append(f"gate-{i}-{campo}-inventado")
        faltam = g.get("faltam")
        if (not isinstance(faltam, list) or not faltam
                or len(faltam) != len(set(map(str, faltam)))
                or not all(_texto_limpo(x) for x in faltam)):
            b.append(f"gate-{i}-faltam-invalido")
        if not _texto_limpo(g.get("lacuna")):
            b.append(f"gate-{i}-lacuna-invalida-ou-contrabando")

    revogados = plan.get("revogados")
    if (not isinstance(revogados, list)
            or len(revogados) != len(set(map(str, revogados)))
            or not all(_sha_ok(x, HEX64) for x in revogados)):
        b.append("revogados-invalido")
        revogados = []
    _check_cadeia(plan.get("exemplos_cadeia"), politica, set(revogados), b)
    if not _texto_limpo(plan.get("notas")):
        b.append("notas-invalidas-ou-contrabando")
    return sorted(set(b))


def main(argv):
    caminho = (Path(argv[1]) if len(argv) > 1
               else Path(__file__).with_name("matriz.json"))
    try:
        plan = json.loads(caminho.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"{TETO} ilegivel:{exc.__class__.__name__}")
        return 1
    bloqueadores = check(plan)
    if bloqueadores:
        print(TETO)
        for x in bloqueadores:
            print(f"- {x}")
        return 1
    print(TETO)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
