"""Gera matriz.json + fixtures gates8 de forma deterministica.

Exemplos de cadeia sao sinteticos rotulados (hashes de sementes de texto),
nunca evidencia real: os gates reais seguem nao-cumpridos, HW=0.
"""
import copy
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gates8_policy import (  # noqa: E402
    DEVICE, ESTADO_UNICO, GATE_IDS, GENESIS, KERNEL, LANE, PROIBIDOS, TETO,
    elo_sha256,
)

AQUI = Path(__file__).resolve().parent
FALTAM = {
    "G0": ["commit-real-da-arvore-7.3", "artefato-com-hash-real"],
    "G1": ["dtc-checkpatch-pycompile-rc0", "testes-unitarios-registrados"],
    "G2": ["build-limpo-registrado", "config-com-hash-real"],
    "G3": ["qemu-smoke-registrado", "marcos-de-boot-registrados"],
    "G4": ["dtb-com-hash-real", "matriz-subsistemas-fechada"],
    "G5": ["revisao-humana-registrada", "plano-rollback-com-hash-real"],
}


def _sha(semente):
    return hashlib.sha256(semente.encode()).hexdigest()


def build_matriz():
    commit = hashlib.sha1(b"gates8-exemplo-sintetico").hexdigest()
    entradas, anterior = [], GENESIS
    for i, gate in enumerate(GATE_IDS[:3]):
        ev = _sha(f"gates8-evidencia-sintetica-{gate}")
        ts = f"2026-12-25T0{i}:00:00-03:00"
        nonce = f"nonce-sintetico-{gate.lower()}"
        elo = elo_sha256(anterior, gate, commit, ev, ts, nonce)
        entradas.append({
            "gate": gate, "evidencia_sha256": ev, "registrado_em": ts,
            "nonce": nonce, "anterior_sha256": anterior, "elo_sha256": elo,
        })
        anterior = elo
    return {
        "lane": LANE, "kernel": KERNEL, "device": DEVICE,
        "flashable": False, "authorizes": False, "executar": False,
        "hw": 0, "veredito": TETO, "acoes_agora": [],
        "gates_cumpridos": [], "proibidos": sorted(PROIBIDOS),
        "politica": {
            "validade_horas": 72, "tolerancia_futuro_s": 120,
            "exige_cadeia": True, "exige_nonce_unico": True,
            "exige_mesmo_commit": True, "aplicado": False, "medido": False,
        },
        "gates": [{
            "gate": g, "estado": ESTADO_UNICO, "evidencia_sha256": None,
            "registrado_em": None, "nonce": None, "faltam": FALTAM[g],
            "lacuna": "sem evidencia real nesta lane; custodia e desenho",
        } for g in GATE_IDS],
        "revogados": [],
        "exemplos_cadeia": {
            "avaliado_em": "2026-12-26T00:00:00-03:00",
            "commit_sha": commit, "entradas": entradas,
        },
        "notas": "cadeia sintetica rotulada; nenhum gate real cumprido",
    }


def _reelo(m, idx):
    """Recomputa elo da entrada idx apos mutacao (isola a falha alvo)."""
    ex = m["exemplos_cadeia"]
    e = ex["entradas"][idx]
    e["elo_sha256"] = elo_sha256(
        e["anterior_sha256"], e["gate"], ex["commit_sha"],
        e["evidencia_sha256"], e["registrado_em"], e["nonce"])
    if idx + 1 < len(ex["entradas"]):
        ex["entradas"][idx + 1]["anterior_sha256"] = e["elo_sha256"]
        _reelo(m, idx + 1)


def build_fixtures():
    base = build_matriz()
    fx = {"pass-politica": base}

    def mut(nome, fn):
        m = copy.deepcopy(base)
        fn(m)
        fx[nome] = m

    mut("fail-authorizes-true", lambda m: m.update(authorizes=True))
    mut("fail-authorizes-string-false",
        lambda m: m.update(authorizes="false"))
    mut("fail-flashable-true", lambda m: m.update(flashable=True))
    mut("fail-executar-zero", lambda m: m.update(executar=0))
    mut("fail-hw-um", lambda m: m.update(hw=1))
    mut("fail-hw-bool", lambda m: m.update(hw=False))
    mut("fail-lane-errada", lambda m: m.update(lane="w1-73-gates"))
    mut("fail-kernel-66", lambda m: m.update(kernel="6.6"))
    mut("fail-campo-extra", lambda m: m.update(extra=1))
    mut("fail-veredito-promovido",
        lambda m: m.update(veredito="pronto-revisao"))
    mut("fail-gate-promovido",
        lambda m: m["gates"][0].update(estado="cumprido"))
    mut("fail-gates-cumpridos-nao-vazio",
        lambda m: m.update(gates_cumpridos=["G0"]))
    mut("fail-evidencia-real-inventada",
        lambda m: m["gates"][0].update(evidencia_sha256=_sha("inventada")))
    mut("fail-validade-bool",
        lambda m: m["politica"].update(validade_horas=True))
    mut("fail-validade-zero",
        lambda m: m["politica"].update(validade_horas=0))
    mut("fail-validade-longa-demais",
        lambda m: m["politica"].update(validade_horas=9999))
    mut("fail-sem-exige-cadeia",
        lambda m: m["politica"].update(exige_cadeia=False))
    mut("fail-politica-aplicada",
        lambda m: m["politica"].update(aplicado=True))
    mut("fail-elo-quebrado",
        lambda m: m["exemplos_cadeia"]["entradas"][1].update(
            elo_sha256=_sha("elo-falso")))
    mut("fail-anterior-quebrado",
        lambda m: m["exemplos_cadeia"]["entradas"][1].update(
            anterior_sha256=_sha("anterior-falso")))

    def replay(m):
        m["exemplos_cadeia"]["entradas"][2]["nonce"] = \
            m["exemplos_cadeia"]["entradas"][0]["nonce"]
        _reelo(m, 2)
    mut("fail-nonce-replay", replay)

    def reuso(m):
        m["exemplos_cadeia"]["entradas"][2]["evidencia_sha256"] = \
            m["exemplos_cadeia"]["entradas"][0]["evidencia_sha256"]
        _reelo(m, 2)
    mut("fail-evidencia-reusada", reuso)

    def expirada(m):
        m["exemplos_cadeia"]["entradas"][0]["registrado_em"] = \
            "2026-12-20T00:00:00-03:00"
        _reelo(m, 0)
    mut("fail-evidencia-expirada", expirada)

    def futura(m):
        m["exemplos_cadeia"]["entradas"][2]["registrado_em"] = \
            "2026-12-26T02:00:00-03:00"
        _reelo(m, 2)
    mut("fail-timestamp-futuro", futura)

    def ordem(m):
        m["exemplos_cadeia"]["entradas"][2]["registrado_em"] = \
            "2026-12-24T00:00:00-03:00"
        _reelo(m, 2)
    mut("fail-ts-fora-de-ordem", ordem)

    mut("fail-evidencia-revogada", lambda m: m.update(
        revogados=[m["exemplos_cadeia"]["entradas"][1]
                   ["evidencia_sha256"]]))
    mut("fail-commit-placeholder",
        lambda m: m["exemplos_cadeia"].update(commit_sha="0" * 40))
    mut("fail-contrabando-acentuado",
        lambda m: m.update(notas="pronto para flásh agora"))
    mut("fail-proibidos-sem-reuso", lambda m: m.update(
        proibidos=[p for p in m["proibidos"] if p != "reusar-evidencia"]))
    return fx


def main():
    (AQUI / "matriz.json").write_text(
        json.dumps(build_matriz(), indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8")
    destino = AQUI / "fixtures"
    destino.mkdir(exist_ok=True)
    for nome, dados in sorted(build_fixtures().items()):
        (destino / f"{nome}.json").write_text(
            json.dumps(dados, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    print(f"matriz + {len(build_fixtures())} fixtures")


if __name__ == "__main__":
    main()
