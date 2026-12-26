#!/usr/bin/env python3
"""Checker fail-closed kvm13. Exit 0 so no teto de desenho; 1 = bloqueadores.

Reprova: vazio, string "false"/"true", bool no lugar de int, negativo,
authorizes/flashable != false estrito, hw != 0, presenca EL2/KVM nao-nula,
alegacao de dispositivo/modulo/VM/vGIC-ITS/LPI virtual, numeros stage-2
inventados, chave extra/faltante e token proibido contrabandeado.
"""
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kvm13_model import (  # noqa: E402
    COMPONENTES, CONTEXTO, PRESENCA_NULA, PREMISSAS_EL2, STAGE2_NULOS,
    TETO, concluir,
)

TOP = {"schema_version", "lane", "marker", "kernel_version", "hw",
       "authorizes", "flashable", "teto", "contexto_dt", "presenca",
       "vgic", "stage2", "componentes", "acoes_agora", "vms",
       "cenarios_sinteticos"}
FORBIDDEN = ["/dev/kvm", "/dev/", "kvm presente", "kvm-presente",
             "vm rodando", "vm-rodando", "maquina virtual rodando",
             "vgic its presente", "vgic-its presente",
             "lpi virtual presente", "modulo carregado",
             "hypervisor ativo", "fastboot", "mkfs", "dd if=", "reboot",
             "autorizo", "pode gravar", "escrita em ufs", "gpt write"]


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


def check(m):
    e = []
    if not isinstance(m, dict) or not m:
        return ["topo vazio/nao-objeto"]
    if set(m) != TOP:
        return [f"chaves topo != schema: {sorted(set(m) ^ TOP)}"]
    # Varredura generica fail-closed sobre todos os valores.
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
    if m["lane"] != "w13-73-kvm13":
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
    ctx = m["contexto_dt"]
    if not isinstance(ctx, dict) or set(ctx) != set(CONTEXTO):
        e.append("contexto_dt fora do schema")
    else:
        for k in ("ram_gib", "cntfrq_mhz"):
            if not is_int(ctx[k]) or ctx[k] != CONTEXTO[k]:
                e.append(f"contexto_dt.{k} != int {CONTEXTO[k]}")
        if ctx["psci"] != CONTEXTO["psci"]:
            e.append("contexto_dt.psci alterado")
        if ctx["gic_its"] is not False:
            e.append("contexto_dt.gic_its deve ser false exato (GIC sem ITS)")
    pres = m["presenca"]
    if not isinstance(pres, dict) or set(pres) != set(PRESENCA_NULA):
        e.append("presenca fora do schema (null explicito obrigatorio)")
    else:
        for k in PRESENCA_NULA:
            if pres[k] is not None:
                e.append(f"presenca.{k} nao-nulo: alegacao sem evidencia")
    vg = m["vgic"]
    if not isinstance(vg, dict) or set(vg) != {
            "modelo", "its_presente", "vgic_its_presente",
            "lpi_virtual_presente", "aplicado", "medido"}:
        e.append("vgic fora do schema")
    else:
        if vg["modelo"] != "design-only-sem-its":
            e.append("vgic.modelo promovido/alterado")
        for k in ("its_presente", "vgic_its_presente",
                  "lpi_virtual_presente", "aplicado", "medido"):
            if vg[k] is not False:
                e.append(f"vgic.{k} deve ser false exato (sem ITS)")
    st = m["stage2"]
    if not isinstance(st, dict) or set(st) != {
            "modelo", "aplicado", "medido", *STAGE2_NULOS}:
        e.append("stage2 fora do schema (null explicito obrigatorio)")
    else:
        if st["modelo"] != "design-only-stage2":
            e.append("stage2.modelo promovido/alterado")
        for k in ("aplicado", "medido"):
            if st[k] is not False:
                e.append(f"stage2.{k} deve ser false exato")
        for k in STAGE2_NULOS:
            if st[k] is not None:
                e.append(f"stage2.{k} nao-nulo: numero inventado")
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
    if m["vms"] != []:
        e.append("vms nao-vazio: nenhuma VM alegada nesta lane")
    cen = m["cenarios_sinteticos"]
    if not isinstance(cen, list) or not cen:
        e.append("cenarios_sinteticos vazio")
        cen = []
    seen, ids = set(), set()
    for c in cen:
        if not isinstance(c, dict) or set(c) != {
                "id", "rotulo", "premissa_el2", "premissa_its", "conclusao"}:
            e.append("cenario fora do schema")
            continue
        if c["id"] in ids or not isinstance(c["id"], str) or not c["id"]:
            e.append("cenario id duplicado/vazio")
        ids.add(c["id"])
        if c["rotulo"] != "sintetico-nao-evidencia":
            e.append(f"{c['id']}: rotulo sintetico ausente")
        if c["premissa_el2"] not in PREMISSAS_EL2:
            e.append(f"{c['id']}: premissa_el2 invalida")
            continue
        seen.add(c["premissa_el2"])
        if c["premissa_its"] is not False:
            e.append(f"{c['id']}: premissa_its deve ser false exato")
        if c["conclusao"] != concluir(c["premissa_el2"]):
            e.append(f"{c['id']}: conclusao promovida/errada")
    if cen and seen != set(PREMISSAS_EL2):
        e.append("cobertura de premissas EL2 incompleta")
    return e


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else (
        Path(__file__).resolve().parent / "kvm13_matrix.json")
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
                      "el2_presente": None, "vms": []},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
