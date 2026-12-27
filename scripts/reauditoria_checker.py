#!/usr/bin/env python3
"""Checker de elegibilidade p/ re-auditoria kernel 7.3 rodin (NAO-FLASHABLE, HW=0).

Decide, dado HEAD + CI, se re-auditoria com credito e elegivel, e reconta
pin/estrito a partir de fontes nomeadas da main (README.md, docs/roadmap.md).
Credito novo NUNCA e emitido aqui: so elegibilidade + recontagem.
Elegivel = HEAD parado (== main atual) E 7/7 workflows completed/success
no mesmo HEAD. Qualquer missing/in_progress/failure/cancelled => nao elegivel.
"""
import argparse, json, os, re, subprocess, sys

REPO = "Deivisan/rodin-arch-kernel-7.3"
EXPECTED = ["ci-apply-check", "ci-build", "ci-dtbs", "ci-guardas",
            "ci-testes-a", "ci-testes-b", "qemu-smoke"]  # kernel-modal: manual, fora
TOTAL = 190
BASELINE = {"pin": 54, "estrito": 37, "refutado": 156, "hw": 0}
LEDGER_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "placar_pin_estrito_ledger.json")
_CELULA = re.compile(r"^[a-z0-9][a-z0-9-]*:[a-z0-9][a-z0-9-]*$")
_SHA40 = re.compile(r"^[0-9a-f]{40}$")


def derive_ledger(ledger: dict) -> dict:
    """Deriva pin/estrito do ledger itemizado (fail-closed).

    Cada entrada exige {celula: 'subsistema:dimensao', prova: str nao vazia,
    sha: 40 hex}. Contagem NUNCA vem de constante: e len() das listas.
    Estado ITEMIZADO so vale se o derivado == alegado; divergencia reprova
    (ValueError). Sem itemizacao completa o estado honesto e NAO-ITEMIZADO.
    """
    if ledger.get("schema") != 1 or ledger.get("total") != TOTAL:
        raise ValueError("ledger schema/total invalido")
    if ledger.get("hw") != 0:
        raise ValueError("ledger hw != 0 (NAO-FLASHABLE)")
    alegado = ledger.get("alegado") or {}
    out = {}
    for nome in ("pin", "estrito"):
        entradas = ledger.get(f"celulas_{nome}")
        if not isinstance(entradas, list):
            raise ValueError(f"ledger celulas_{nome} nao e lista")
        vistas = set()
        for e in entradas:
            if not isinstance(e, dict) or set(e) != {"celula", "prova", "sha"}:
                raise ValueError(f"ledger {nome}: entrada fora do schema {e!r}")
            if not _CELULA.match(str(e["celula"])):
                raise ValueError(f"ledger {nome}: celula invalida {e['celula']!r}")
            if not str(e["prova"]).strip():
                raise ValueError(f"ledger {nome}: prova vazia {e['celula']}")
            if not _SHA40.match(str(e["sha"])):
                raise ValueError(f"ledger {nome}: sha nao-40hex {e['celula']}")
            if e["celula"] in vistas:
                raise ValueError(f"ledger {nome}: celula duplicada {e['celula']}")
            vistas.add(e["celula"])
        out[nome] = len(entradas)
        out[f"celulas_{nome}"] = vistas
    if not out["celulas_estrito"] <= out["celulas_pin"]:
        raise ValueError("ledger estrito nao e subconjunto do pin")
    itemizado = (out["pin"], out["estrito"]) == (alegado.get("pin"), alegado.get("estrito"))
    estado = ledger.get("estado")
    if estado == "ITEMIZADO" and not itemizado:
        raise ValueError(
            f"ledger afirma ITEMIZADO mas deriva pin={out['pin']} "
            f"estrito={out['estrito']} != alegado {alegado} (fail-closed)")
    if estado not in ("ITEMIZADO", "NAO-ITEMIZADO"):
        raise ValueError(f"ledger estado desconhecido: {estado!r}")
    return {"pin_derivado": out["pin"], "estrito_derivado": out["estrito"],
            "alegado": alegado, "estado": "ITEMIZADO" if itemizado else "NAO-ITEMIZADO",
            "itemizado": itemizado,
            "pin_menos_estrito_nao_nomeadas": (
                alegado.get("pin", 0) - alegado.get("estrito", 0)
                if not itemizado else out["pin"] - out["estrito"])}


def afirmar_itemizado(ledger: dict) -> dict:
    """Unico caminho p/ afirmar 54/37 como itemizado: deriva ou reprova."""
    d = derive_ledger(ledger)
    if not d["itemizado"]:
        raise ValueError(
            f"NAO-ITEMIZADO: derivado pin={d['pin_derivado']} "
            f"estrito={d['estrito_derivado']} != alegado {d['alegado']}; "
            "54/37 nao pode ser afirmado como itemizado")
    return d


def recount(readme: str, roadmap: str = "") -> dict:
    """Reconta das fontes nomeadas; erro explicito se padrao sumir (fail-closed)."""
    def grab(pat, text, label):
        m = re.search(pat, text)
        if not m:
            raise ValueError(f"padrao ausente: {label}")
        return int(m.group(1)), int(m.group(2))
    pin, den = grab(r"pin\s+na main é\s+(\d+)/(\d+)", readme, "README pin")
    est, den2 = grab(r"auditado estrito é\s+(\d+)/(\d+)", readme, "README estrito")
    ref, den3 = grab(r"\((\d+)/(\d+)\) divulgados", readme, "README refutado")
    hw, den4 = grab(r"Hardware segue \*\*(\d+)/(\d+)\*\*", readme, "README hw")
    if not (den == den2 == den3 == den4 == TOTAL):
        raise ValueError(f"denominador != {TOTAL}: {den},{den2},{den3},{den4}")
    if not (0 <= hw <= est <= pin <= TOTAL):
        raise ValueError(f"ordem invalida hw={hw} estrito={est} pin={pin}")
    out = {"pin": pin, "estrito": est, "refutado": ref, "hw": hw, "total": TOTAL,
           "confere_baseline": (pin, est, ref, hw) ==
           (BASELINE["pin"], BASELINE["estrito"], BASELINE["refutado"], BASELINE["hw"])}
    if roadmap:  # fonte cruzada nomeada: docs/roadmap.md linha de estado
        rpin, rden = grab(r"\((\d+)/(\d+) células\)", roadmap, "roadmap pin")
        out["roadmap_pin"] = rpin
        out["roadmap_confere_pin"] = (rpin == pin and rden == TOTAL)
    return out


def eligibility(head: str, main_head: str, runs: list) -> dict:
    """runs: [{name,status,conclusion,head_sha}]. Ultimo run por workflow no HEAD."""
    by = {}
    for r in runs:
        if r.get("head_sha", "").startswith(head[:7]) or head.startswith(r.get("head_sha", "x")[:7]):
            by[r["name"]] = r  # ordem da API: mais recente primeiro; mantem 1o visto abaixo
    # refaz mantendo o primeiro (mais recente) por nome
    by = {}
    for r in runs:
        sha = r.get("head_sha", "")
        if (sha.startswith(head) or head.startswith(sha)) and r["name"] not in by:
            by[r["name"]] = r
    per, reasons = {}, []
    for wf in EXPECTED:
        r = by.get(wf)
        if r is None:
            per[wf] = "missing"; reasons.append(f"{wf}:missing")
        elif r.get("status") != "completed":
            per[wf] = r.get("status", "?"); reasons.append(f"{wf}:{per[wf]}")
        elif r.get("conclusion") != "success":
            per[wf] = r.get("conclusion", "?"); reasons.append(f"{wf}:{per[wf]}")
        else:
            per[wf] = "success"
    parado = bool(main_head) and (main_head.startswith(head) or head.startswith(main_head))
    if not parado:
        reasons.append(f"head_movido:{head[:7]}!={main_head[:7]}")
    green = sum(1 for v in per.values() if v == "success")
    return {"elegivel": parado and green == len(EXPECTED), "head_parado": parado,
            "verdes": f"{green}/{len(EXPECTED)}", "por_workflow": per, "motivos": reasons}


def gh_json(path):
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise RuntimeError(f"gh api {path}: {out.stderr.strip()[:200]}")
    return json.loads(out.stdout)


def fetch_live(head):
    import base64
    main_head = gh_json(f"repos/{REPO}/branches/main")["commit"]["sha"]
    runs = gh_json(f"repos/{REPO}/actions/runs?per_page=30&branch=main")["workflow_runs"]
    def content(p):
        return base64.b64decode(gh_json(f"repos/{REPO}/contents/{p}")["content"]).decode()
    return main_head, runs, content("README.md"), content("docs/roadmap.md")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--head", required=True)
    ap.add_argument("--fixture", help="JSON offline {main_head,runs,readme,roadmap}")
    ap.add_argument("--ledger", default=LEDGER_PATH,
                    help="ledger pin/estrito itemizado (default: ao lado do script)")
    a = ap.parse_args(argv)
    if a.fixture:
        d = json.load(open(a.fixture))
        main_head, runs, readme, roadmap = d["main_head"], d["runs"], d["readme"], d.get("roadmap", "")
    else:
        main_head, runs, readme, roadmap = fetch_live(a.head)
    result = {"head": a.head, "main_head": main_head,
              "elegibilidade": eligibility(a.head, main_head, runs),
              "recontagem": recount(readme, roadmap),
              "ledger": derive_ledger(json.load(open(a.ledger))),
              "credito_novo": 0, "flashable": False}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result["elegibilidade"]["elegivel"] else 2


if __name__ == "__main__":
    sys.exit(main())
