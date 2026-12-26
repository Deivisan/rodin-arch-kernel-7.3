#!/usr/bin/env python3
"""Checker fail-closed directio17. Exit 0 so no teto de desenho.

Reprova: vazio, string "false"/"true", bool no lugar de int, negativo,
authorizes/flashable != false estrito, hw != 0, presenca nao-nula
(presente ou ausente), arquivo aberto/flag aplicada, alinhamento
validado, submissao/fallback observado, I/O alegado, numero
inventado, contrabando de io_uring/block-io (lanes iouring14/io16 nao
duplicadas), chave extra/faltante, token proibido.
"""
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from directio17_model import (  # noqa: E402
    COMPONENTES, CONTEXTO, NUMEROS_NULOS, PRESENCA_NULA, PREMISSAS,
    TETO, concluir,
)

TOP = {"schema_version", "lane", "marker", "kernel_version", "hw",
       "authorizes", "flashable", "teto", "contexto", "presenca",
       "abertura", "alinhamento", "caminho_dio", "operacoes",
       "numeros", "componentes", "acoes_agora", "operacoes_io",
       "submissoes", "cenarios_sinteticos"}
FORBIDDEN = ["/dev/", "/sys/block", "o_direct ativo", "o-direct ativo",
             "direct io ativo", "direct-io ativo", "dio ativo",
             "arquivo aberto com", "flag aplicada no",
             "alinhamento validado no", "fallback observado no",
             "bypass medido", "cache bypass medido",
             "io executado", "leitura direta executada",
             "escrita direta executada", "leitura executada",
             "escrita executada", "dispositivo aberto",
             "iops medidos", "throughput medido", "fio rodado",
             "oflag=direct", "direct=1", "dd if=",
             "sqpoll", "fixed buffers", "io_uring presente",
             "iouring presente", "ring criado",
             "bfq ativo", "escalonador trocado", "echo bfq",
             "fastboot", "mkfs", "reboot", "autorizo",
             "pode gravar", "gpt write"]


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower())
                   if not unicodedata.combining(c))


def walk(obj):
    yield obj
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(k)
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def bloco_false(e, m, nome, modelo, chaves):
    b = m[nome]
    if not isinstance(b, dict) or set(b) != {"modelo", *chaves}:
        e.append(f"{nome} fora do schema")
        return
    if b["modelo"] != modelo:
        e.append(f"{nome}.modelo promovido/alterado")
    for k in chaves:
        if b[k] is not False:
            e.append(f"{nome}.{k} deve ser false exato (sem alegacao)")


def check(m):
    e = []
    if not isinstance(m, dict) or not m:
        return ["topo vazio/nao-objeto"]
    if set(m) != TOP:
        return [f"chaves topo != schema: {sorted(set(m) ^ TOP)}"]
    for v in walk(m):
        if isinstance(v, str):
            if not v.strip():
                e.append("string vazia")
            if norm(v.strip()) in ("false", "true"):
                e.append(f"string booleana contrabandeada: {v!r}")
            for tok in FORBIDDEN:
                if tok in norm(v):
                    e.append(f"token proibido contrabandeado: {tok!r}")
        elif is_int(v) and v < 0:
            e.append(f"inteiro negativo: {v}")
    if not is_int(m["schema_version"]) or m["schema_version"] != 1:
        e.append("schema_version != int 1")
    if m["lane"] != "w17-73-directio17":
        e.append("lane errada")
    if m["marker"] != "NAO-FLASHABLE":
        e.append("marker != NAO-FLASHABLE")
    if m["kernel_version"] != "7.3":
        e.append("kernel_version != 7.3")
    if not is_int(m["hw"]) or m["hw"] != 0:
        e.append("hw != int 0 (bool/string/negativo reprovam)")
    for k in ("authorizes", "flashable"):
        if m[k] is not False:
            e.append(f"{k} nao e false booleano exato")
    if m["teto"] != TETO:
        e.append("teto promovido/alterado")
    ctx = m["contexto"]
    if not isinstance(ctx, dict) or set(ctx) != set(CONTEXTO):
        e.append("contexto fora do schema")
    else:
        for k in ("placar_num", "placar_den"):
            if not is_int(ctx[k]) or ctx[k] != CONTEXTO[k]:
                e.append(f"contexto.{k} != int {CONTEXTO[k]}")
        if ctx["kernel"] != CONTEXTO["kernel"]:
            e.append("contexto.kernel alterado")
    pres = m["presenca"]
    if not isinstance(pres, dict) or set(pres) != set(PRESENCA_NULA):
        e.append("presenca fora do schema (null explicito obrigatorio)")
    else:
        for k in PRESENCA_NULA:
            if pres[k] is not None:
                e.append(f"presenca.{k} nao-nulo: alegacao sem evidencia")
    bloco_false(e, m, "abertura", "design-only-o-direct",
                ["arquivo_aberto", "flag_aplicada", "aplicado", "medido"])
    bloco_false(e, m, "alinhamento", "design-only-alinhamento-dio",
                ["buffer_alocado", "validado", "aplicado", "medido"])
    bloco_false(e, m, "caminho_dio", "design-only-iomap-dio",
                ["submetido", "fallback_observado", "aplicado", "medido"])
    bloco_false(e, m, "operacoes", "design-only-sem-io",
                ["leitura_direta_executada", "escrita_direta_executada",
                 "dispositivo_aberto", "aplicado", "medido"])
    num = m["numeros"]
    if not isinstance(num, dict) or set(num) != {
            "modelo", "aplicado", "medido", *NUMEROS_NULOS}:
        e.append("numeros fora do schema (null explicito obrigatorio)")
    else:
        if num["modelo"] != "design-only-numeros":
            e.append("numeros.modelo promovido/alterado")
        for k in ("aplicado", "medido"):
            if num[k] is not False:
                e.append(f"numeros.{k} deve ser false exato")
        for k in NUMEROS_NULOS:
            if num[k] is not None:
                e.append(f"numeros.{k} nao-nulo: numero/estado inventado")
    comp = m["componentes"]
    if (not isinstance(comp, list)
            or [c.get("id") if isinstance(c, dict) else None
                for c in comp] != [c["id"] for c in COMPONENTES]):
        e.append("componentes != canonicos em ordem")
    else:
        for c, ref in zip(comp, COMPONENTES):
            if set(c) != {"id", "status", "depende_de", "lacuna", "faltam"}:
                e.append(f"{c['id']}: chaves fora do schema")
                continue
            if c["status"] != ref["status"]:
                e.append(f"{c['id']}: status promovido/alterado")
            if c["depende_de"] != ref["depende_de"]:
                e.append(f"{c['id']}: depende_de enfraquecido/alterado")
            if (not isinstance(c["faltam"], list) or not c["faltam"]
                    or not all(isinstance(x, str) and x.strip()
                               for x in c["faltam"])):
                e.append(f"{c['id']}: faltam vazio/invalido")
            if not isinstance(c["lacuna"], str) or not c["lacuna"].strip():
                e.append(f"{c['id']}: lacuna vazia")
    if m["acoes_agora"] != []:
        e.append("acoes_agora nao-vazio")
    if m["operacoes_io"] != []:
        e.append("operacoes_io nao-vazio: I/O alegado")
    if m["submissoes"] != []:
        e.append("submissoes nao-vazio: nenhuma submissao alegada")
    cen = m["cenarios_sinteticos"]
    if not isinstance(cen, list) or not cen:
        e.append("cenarios_sinteticos vazio")
        cen = []
    seen, ids = set(), set()
    for c in cen:
        if not isinstance(c, dict) or set(c) != {
                "id", "rotulo", "premissa_presenca",
                "premissa_io_executado", "conclusao"}:
            e.append("cenario fora do schema")
            continue
        if c["id"] in ids or not isinstance(c["id"], str) or not c["id"]:
            e.append("cenario id duplicado/vazio")
        ids.add(c["id"])
        if c["rotulo"] != "sintetico-nao-evidencia":
            e.append(f"{c['id']}: rotulo sintetico ausente")
        if c["premissa_presenca"] not in PREMISSAS:
            e.append(f"{c['id']}: premissa_presenca invalida")
            continue
        seen.add(c["premissa_presenca"])
        if c["premissa_io_executado"] is not False:
            e.append(f"{c['id']}: premissa_io_executado deve ser false exato")
        if c["conclusao"] != concluir(c["premissa_presenca"]):
            e.append(f"{c['id']}: conclusao promovida/errada")
    if cen and seen != set(PREMISSAS):
        e.append("cobertura de premissas incompleta")
    return e


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else (
        Path(__file__).resolve().parent / "directio17_matrix.json")
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed
        print(f"FAIL leitura/json: {exc}", file=sys.stderr)
        return 1
    errs = check(m)
    if errs:
        for x in errs:
            print(f"BLOQUEADO: {x}", file=sys.stderr)
        return 1
    print(json.dumps({"veredito": TETO, "hw": 0, "authorizes": False,
                      "o_direct_suportado": None, "operacoes_io": []},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
