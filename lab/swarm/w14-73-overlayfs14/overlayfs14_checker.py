"""overlayfs14_checker — desenho overlayfs null honesto, fail-closed (w14).

NAO-FLASHABLE, HW=0, authorizes=false, verdict BLOCKED. Desenho de
rootfs RO (lower) + tmpfs (upper/work): nenhum mount e alegado,
executado ou autorizado nesta lane. Preencher lower/upper/work/
merged, tamanho de tmpfs ou opcoes sem rootfs confirmado, decisao
registrada, medicao de RAM ou HW seria invencao plausivel.
Proveniencia tambem e null (nao ha dado).
CLI: exit 0 = desenho null honesto; 1 = FAIL; 2 = uso/IO/JSON.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from overlayfs14_slots import PLACEHOLDERS, REGISTRO, SLOTS  # noqa: E402
from overlayfs14_ledger import validar_resumo  # noqa: E402

SCHEMA = "w14-73-overlayfs14/v1"
LANE = "w14-73-overlayfs14"
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
CHAVES_TOPO = {
    "schema", "lane", "kernel", "estado", "verdict", "authorizes",
    "flashable", "hw_executado", "gates", "desenho",
}
CHAVES_DESENHO = {"slots", "proveniencia", "resumo"}
CHAVES_SLOT = {"slot", "valor", "motivo", "evidencia_faltante", "desbloqueio"}


def _floats(obj, caminho="$"):
    if type(obj) is float:
        yield caminho
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _floats(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _floats(v, f"{caminho}[{i}]")


def validar(doc):
    """Retorna lista de erros; vazia = desenho null honesto (BLOCKED)."""
    erros = []
    if not isinstance(doc, dict):
        return ["topo: nao e objeto"]
    if set(doc.keys()) != CHAVES_TOPO:
        erros.append("topo: chaves extra/faltando")
        return erros
    for caminho in _floats(doc):
        erros.append(f"float proibido em {caminho}")
    if doc["schema"] != SCHEMA:
        erros.append("schema divergente")
    if doc["lane"] != LANE:
        erros.append("lane divergente")
    if doc["kernel"] != "7.3":
        erros.append("kernel divergente (lane e 7.3)")
    if doc["estado"] != "NULO_HONESTO":
        erros.append("estado: so NULO_HONESTO nesta lane (mount desenhado exige evidencia)")
    if doc["verdict"] != "BLOCKED":
        erros.append("verdict: tem de ser BLOCKED")
    if doc["authorizes"] is not False:
        erros.append("authorizes: tem de ser false (0/\"false\" nao passa)")
    if doc["flashable"] is not False:
        erros.append("flashable: tem de ser false (NAO-FLASHABLE)")
    if type(doc["hw_executado"]) is not int or doc["hw_executado"] != 0:
        erros.append("hw_executado: tem de ser int 0 (HW=0)")
    gates = doc["gates"]
    if not isinstance(gates, dict) or set(gates.keys()) != set(GATES):
        erros.append("gates: conjunto divergente dos 6 gates")
    elif any(gates[g] != "NAO-RODADO" for g in GATES):
        erros.append("gates: todos NAO-RODADO nesta lane (PASS inventado e FAIL)")

    desenho = doc["desenho"]
    if not isinstance(desenho, dict) or set(desenho.keys()) != CHAVES_DESENHO:
        erros.append("desenho: chaves extra/faltando")
        return erros
    if desenho["proveniencia"] is not None:
        erros.append("proveniencia: nao-nula sem dado e invencao (null honesto)")
    slots = desenho["slots"]
    if not isinstance(slots, list):
        erros.append("slots: nao e lista")
        return erros
    nomes = [s.get("slot") if isinstance(s, dict) else None for s in slots]
    if nomes != list(SLOTS):
        erros.append("slots: conjunto/ordem divergem do registro canonico")
    for s in slots:
        if not isinstance(s, dict) or set(s.keys()) != CHAVES_SLOT:
            erros.append("slot: chaves extra/faltando")
            continue
        nome = s["slot"]
        if nome not in REGISTRO:
            erros.append(f"slot desconhecido: {nome!r}")
            continue
        if s["valor"] is not None:
            if isinstance(s["valor"], str) and s["valor"].strip().lower() in PLACEHOLDERS:
                erros.append(f"{nome}: placeholder nao e null honesto")
            else:
                erros.append(f"{nome}: valor preenchido sem evidencia (invencao)")
        motivos, evidencias, desbloqueios, _ = REGISTRO[nome]
        if s["motivo"] not in motivos:
            erros.append(f"{nome}: motivo invalido/incompativel com o slot")
        if s["evidencia_faltante"] not in evidencias:
            erros.append(f"{nome}: evidencia_faltante invalida/incompativel")
        if s["desbloqueio"] not in desbloqueios:
            erros.append(f"{nome}: desbloqueio invalido/incompativel")
    erros.extend(validar_resumo(desenho["resumo"], slots))
    return erros


def _sem_duplicadas(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"chave JSON duplicada: {k}")
        obj[k] = v
    return obj


def carregar(texto):
    def constante(c):
        raise ValueError(f"constante JSON proibida: {c}")
    return json.loads(texto, object_pairs_hook=_sem_duplicadas,
                      parse_constant=constante)


def main(argv):
    if len(argv) != 2:
        print("uso: overlayfs14_checker.py <arquivo.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            doc = carregar(f.read())
    except (OSError, ValueError) as e:
        print(f"FAIL leitura/JSON: {e}")
        return 2
    erros = validar(doc)
    if erros:
        for e in erros:
            print(f"FAIL {e}")
        return 1
    print("OK desenho null honesto (BLOCKED, NAO-FLASHABLE, HW=0, sem mount alegado)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
