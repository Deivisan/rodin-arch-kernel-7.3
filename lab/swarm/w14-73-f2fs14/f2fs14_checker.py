"""f2fs14_checker — desenho F2FS vs rootfs RO/erofs9, fail-closed.

NAO-FLASHABLE, HW=0, authorizes=false, verdict BLOCKED. Nenhum mount
nem formatacao e alegado; zero escrita em UFS. Decisoes de relacao sao
fixas (rootfs erofs ro, upper tmpfs, F2FS so candidato futuro a dados
persistentes); slots dependentes de particao/kernel/HW sao null
honesto. CLI: 0 = desenho valido (BLOCKED); 1 = FAIL; 2 = uso/IO/JSON
ou token perigoso recusado.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from f2fs14_slots import DECISOES, PLACEHOLDERS, REGISTRO, SLOTS  # noqa: E402

SCHEMA = "w14-73-f2fs14/v1"
LANE = "w14-73-f2fs14"
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
CHAVES_TOPO = {"schema", "lane", "kernel", "estado", "verdict",
               "authorizes", "flashable", "hw_executado", "gates",
               "desenho"}
CHAVES_DESENHO = {"decisoes", "slots", "proveniencia", "resumo"}
CHAVES_SLOT = {"slot", "valor", "motivo", "evidencia_faltante",
               "desbloqueio"}
CHAVES_RESUMO = {"slots_total", "slots_nulos", "slots_preenchidos",
                 "decisoes_total"}
# Tokens de comando/dispositivo: presenca em qualquer string recusa (rc2).
TOKENS_PERIGOSOS = ("fastboot", "mkfs", "dd if=", "/dev/block",
                    "remount,rw", "blkdiscard", "fstrim", "reboot",
                    "mount -t", "mount /", "wipefs", "sgdisk", "parted")


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(k)
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _floats(obj, caminho="$"):
    if type(obj) is float:
        yield caminho
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _floats(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _floats(v, f"{caminho}[{i}]")


def token_perigoso(doc):
    for s in _strings(doc):
        baixo = s.lower()
        for tok in TOKENS_PERIGOSOS:
            if tok in baixo:
                return tok
    return None


def _validar_resumo(resumo, slots):
    erros = []
    if not isinstance(resumo, dict) or set(resumo.keys()) != CHAVES_RESUMO:
        return ["resumo: chaves extra/faltando"]
    esperado = {
        "slots_total": len(slots),
        "slots_nulos": sum(1 for s in slots
                           if isinstance(s, dict) and s.get("valor") is None),
        "slots_preenchidos": sum(
            1 for s in slots
            if isinstance(s, dict) and s.get("valor") is not None),
        "decisoes_total": len(DECISOES),
    }
    for k, v in esperado.items():
        if type(resumo[k]) is not int or resumo[k] != v:
            erros.append(f"resumo.{k}: divergente do recalculado "
                         f"(bool nao e int)")
    return erros


def validar(doc):
    """Lista de erros; vazia = desenho valido (BLOCKED, null honesto)."""
    erros = []
    if not isinstance(doc, dict):
        return ["topo: nao e objeto"]
    if set(doc.keys()) != CHAVES_TOPO:
        return ["topo: chaves extra/faltando"]
    for caminho in _floats(doc):
        erros.append(f"float proibido em {caminho}")
    if doc["schema"] != SCHEMA:
        erros.append("schema divergente")
    if doc["lane"] != LANE:
        erros.append("lane divergente")
    if doc["kernel"] != "7.3":
        erros.append("kernel divergente (lane e 7.3)")
    if doc["estado"] != "NULO_HONESTO":
        erros.append("estado: so NULO_HONESTO nesta lane")
    if doc["verdict"] != "BLOCKED":
        erros.append("verdict: tem de ser BLOCKED")
    if doc["authorizes"] is not False:
        erros.append("authorizes: tem de ser false (0/'false' nao passa)")
    if doc["flashable"] is not False:
        erros.append("flashable: tem de ser false (NAO-FLASHABLE)")
    if type(doc["hw_executado"]) is not int or doc["hw_executado"] != 0:
        erros.append("hw_executado: tem de ser int 0 (HW=0)")
    gates = doc["gates"]
    if not isinstance(gates, dict) or set(gates.keys()) != set(GATES):
        erros.append("gates: conjunto divergente dos 6 gates")
    elif any(gates[g] != "NAO-RODADO" for g in GATES):
        erros.append("gates: todos NAO-RODADO (PASS inventado e FAIL)")

    desenho = doc["desenho"]
    if not isinstance(desenho, dict) or set(desenho.keys()) != CHAVES_DESENHO:
        erros.append("desenho: chaves extra/faltando")
        return erros
    if desenho["proveniencia"] is not None:
        erros.append("proveniencia: nao-nula sem dado e invencao")
    # Decisoes: igualdade exata, com bool != int (0 nao e false aqui).
    decisoes = desenho["decisoes"]
    if not isinstance(decisoes, dict) or set(decisoes.keys()) != set(DECISOES):
        erros.append("decisoes: chaves extra/faltando")
    else:
        for k, esperado in DECISOES.items():
            atual = decisoes[k]
            if type(atual) is not type(esperado) or atual != esperado:
                erros.append(
                    f"decisoes.{k}: esperado {esperado!r} "
                    f"(rootfs erofs ro, upper tmpfs, F2FS nao adotado, "
                    f"sem mount/format, zero escrita)")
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
            if isinstance(s["valor"], str) and \
                    s["valor"].strip().lower() in PLACEHOLDERS:
                erros.append(f"{nome}: placeholder nao e null honesto")
            else:
                erros.append(f"{nome}: valor preenchido sem evidencia "
                             f"(mount/format/tamanho alegado e invencao)")
        motivos, evidencias, desbloqueios = REGISTRO[nome]
        if s["motivo"] not in motivos:
            erros.append(f"{nome}: motivo invalido/incompativel")
        if s["evidencia_faltante"] not in evidencias:
            erros.append(f"{nome}: evidencia_faltante invalida/incompativel")
        if s["desbloqueio"] not in desbloqueios:
            erros.append(f"{nome}: desbloqueio invalido/incompativel")
    erros.extend(_validar_resumo(desenho["resumo"], slots))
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
        print("uso: f2fs14_checker.py <arquivo.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            doc = carregar(f.read())
    except (OSError, ValueError) as e:
        print(f"FAIL leitura/JSON: {e}")
        return 2
    tok = token_perigoso(doc)
    if tok is not None:
        print(f"RECUSADO token perigoso: {tok!r} (zero escrita/mount)")
        return 2
    erros = validar(doc)
    if erros:
        for e in erros:
            print(f"FAIL {e}")
        return 1
    print("OK desenho F2FS null honesto (BLOCKED, NAO-FLASHABLE, HW=0, "
          "sem mount/format, writes_ufs=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
