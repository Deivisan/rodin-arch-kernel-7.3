#!/usr/bin/env python3
"""w11-73-mfd11: desenho de MFD cells do PMIC (forma, fail-closed).

Eixo: decomposicao pai MFD -> cells filhas (ids, janelas de registrador
dentro da janela do pai, indices IRQ, dependencias e ordem probe/remocao).
NAO valida rails (w1-73-pmic) nem eventos evdev (w7-73-pmic7), NAO afirma
nenhum filho real do rodin: na matriz canonica `filhos` e null e, mesmo no
desenho sintetico de forma, `driver`/`compatible` de cada filho sao null
obrigatorios. NAO-FLASHABLE, HW=0, authorizes=false, verdict BLOCKED.
"""
import json
import re
import sys

SCHEMA = "w11-73-mfd11/v1"
LANE = "w11-73-mfd11"
KERNEL = "7.3"
SOC = "MT6899"
GATES = (
    "extracao_cells_73",
    "binding_mfd_73",
    "probe_filhos_73",
    "irq_pmic_73",
    "suspend_resume_filhos",
    "ok_explicito_hw",
)
CLAIMS = (
    "bind_pai_73",
    "probe_filhos_73",
    "irq_funcional_73",
    "transfers_hw66_73",
)
# Papeis genericos de forma; nao sao filhos afirmados do aparelho.
PAPEIS = ("regulador", "teclas", "rtc", "carregador", "adc", "gpio",
          "watchdog", "outro")
TRIGGERS = ("level_low", "level_high", "edge_rising", "edge_falling",
            "edge_both")
NOME_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

TOP_KEYS = {"schema", "lane", "kernel", "soc", "verdict", "authorizes",
            "flashable", "hw_executado", "gates", "estado", "desenho",
            "proveniencia", "claims"}
DESENHO_KEYS = {"pai", "filhos", "ordem_probe", "ordem_remocao", "resumo"}
PAI_KEYS = {"nome", "janela_regmap_bytes", "stride_bytes", "irq_total"}
FILHO_KEYS = {"nome", "id", "papel", "janela", "irq", "depende_de",
              "driver", "compatible"}
JANELA_KEYS = {"offset", "size"}
IRQ_KEYS = {"indice", "trigger"}
RESUMO_KEYS = {"total", "com_irq", "com_janela", "bytes_janelas"}
PROV_KEYS = {"fonte", "metodo", "sha256"}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _sem_float(v, caminho, erros):
    if isinstance(v, float):
        erros.append(f"float proibido em {caminho}")
    elif isinstance(v, dict):
        for k, x in v.items():
            _sem_float(x, f"{caminho}.{k}", erros)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            _sem_float(x, f"{caminho}[{i}]", erros)


def _chaves(obj, esperado, caminho, erros):
    if not isinstance(obj, dict):
        erros.append(f"{caminho} deve ser objeto")
        return False
    extra = sorted(set(obj) - esperado)
    faltando = sorted(esperado - set(obj))
    if extra:
        erros.append(f"chave extra em {caminho}: {','.join(extra)}")
    if faltando:
        erros.append(f"chave faltando em {caminho}: {','.join(faltando)}")
    return not extra and not faltando


def _validar_pai(pai, erros):
    """Retorna (janela_bytes, irq_total) validos ou (None, None)."""
    if not _chaves(pai, PAI_KEYS, "desenho.pai", erros):
        return None, None
    nome = pai["nome"]
    if not isinstance(nome, str) or not NOME_RE.match(nome):
        erros.append("pai.nome fora da forma")
    janela = pai["janela_regmap_bytes"]
    janela_ok = None
    if not _is_int(janela) or not (256 <= janela <= 65536) \
            or (janela & (janela - 1)) != 0:
        erros.append("pai.janela_regmap_bytes deve ser potencia de 2 "
                     "em 256..65536")
    else:
        janela_ok = janela
    if not _is_int(pai["stride_bytes"]) or pai["stride_bytes"] != 4:
        erros.append("pai.stride_bytes deve ser int 4 (politica de forma)")
    irq_total = pai["irq_total"]
    irq_ok = None
    if not _is_int(irq_total) or not (0 <= irq_total <= 32):
        erros.append("pai.irq_total deve ser int em 0..32")
    else:
        irq_ok = irq_total
    return janela_ok, irq_ok


def _validar_filhos(filhos, janela_pai, irq_total, erros):
    """Valida cells; retorna dict nome->filho (so nomes validos unicos)."""
    por_nome = {}
    if not isinstance(filhos, list) or not (1 <= len(filhos) <= 16):
        erros.append("desenho.filhos deve ser lista de 1..16 cells")
        return por_nome
    nomes = []
    ids = []
    irq_indices = []
    janelas = []  # (inicio, fim, nome)
    for i, f in enumerate(filhos):
        cam = f"desenho.filhos[{i}]"
        if not _chaves(f, FILHO_KEYS, cam, erros):
            continue
        nome = f["nome"]
        if not isinstance(nome, str) or not NOME_RE.match(nome):
            erros.append(f"{cam}.nome fora da forma")
            nome = None
        else:
            nomes.append(nome)
            if nome in por_nome:
                erros.append(f"nome de filho duplicado: {nome}")
            else:
                por_nome[nome] = f
        if not _is_int(f["id"]) or not (0 <= f["id"] <= 63):
            erros.append(f"{cam}.id deve ser int em 0..63")
        else:
            ids.append(f["id"])
        if f["papel"] not in PAPEIS:
            erros.append(f"{cam}.papel invalido")
        # Desenho nao e bind: driver/compatible sempre null nesta lane.
        if f["driver"] is not None:
            erros.append(f"{cam}.driver deve ser null (sem bind afirmado)")
        if f["compatible"] is not None:
            erros.append(f"{cam}.compatible deve ser null "
                         "(sem binding afirmado)")
        jan = f["janela"]
        if jan is not None:
            if _chaves(jan, JANELA_KEYS, f"{cam}.janela", erros):
                off, size = jan["offset"], jan["size"]
                if not _is_int(off) or off < 0 or not _is_int(size) \
                        or size <= 0:
                    erros.append(f"{cam}.janela offset/size invalidos")
                elif off % 4 or size % 4:
                    erros.append(f"{cam}.janela desalinhada do stride 4")
                else:
                    if janela_pai is not None and off + size > janela_pai:
                        erros.append(f"{cam}.janela fora da janela do pai")
                    janelas.append((off, off + size, nome or cam))
        irq = f["irq"]
        if irq is not None:
            if _chaves(irq, IRQ_KEYS, f"{cam}.irq", erros):
                idx = irq["indice"]
                if not _is_int(idx) or idx < 0:
                    erros.append(f"{cam}.irq.indice invalido")
                else:
                    if irq_total is not None and idx >= irq_total:
                        erros.append(f"{cam}.irq.indice >= irq_total do pai")
                    irq_indices.append(idx)
                if irq["trigger"] not in TRIGGERS:
                    erros.append(f"{cam}.irq.trigger invalido")
        deps = f["depende_de"]
        if not isinstance(deps, list) or any(
                not isinstance(d, str) for d in deps):
            erros.append(f"{cam}.depende_de deve ser lista de nomes")
        else:
            if deps != sorted(set(deps)):
                erros.append(f"{cam}.depende_de deve ser unico e ordenado")
            if nome is not None and nome in deps:
                erros.append(f"{cam}.depende_de contem o proprio filho")
    if nomes != sorted(nomes):
        erros.append("filhos fora de ordem canonica crescente por nome")
    if len(ids) == len(filhos) and sorted(ids) != list(range(len(filhos))):
        erros.append("ids dos filhos devem ser exatamente 0..n-1 "
                     "(sem duplicado nem buraco)")
    if len(irq_indices) != len(set(irq_indices)):
        erros.append("irq.indice duplicado entre filhos")
    janelas.sort()
    for (a0, a1, an), (b0, _b1, bn) in zip(janelas, janelas[1:]):
        if b0 < a1:
            erros.append(f"janelas sobrepostas: {an} e {bn}")
    # Dependencias: conhecidas + DAG aciclico.
    for nome, f in por_nome.items():
        deps = f.get("depende_de")
        if isinstance(deps, list):
            for d in deps:
                if isinstance(d, str) and d not in por_nome:
                    erros.append(f"dependencia desconhecida: {nome}->{d}")
    estado = {}  # 0=visitando 1=pronto

    def visita(n, pilha):
        estado[n] = 0
        deps = por_nome[n].get("depende_de")
        for d in deps if isinstance(deps, list) else []:
            if d not in por_nome:
                continue
            if estado.get(d) == 0:
                erros.append("ciclo de dependencias: "
                             + "->".join(pilha + [n, d]))
            elif d not in estado:
                visita(d, pilha + [n])
        estado[n] = 1

    for n in por_nome:
        if n not in estado:
            visita(n, [])
    return por_nome


def _validar_ordens(desenho, por_nome, erros):
    probe = desenho["ordem_probe"]
    remocao = desenho["ordem_remocao"]
    nomes = set(por_nome)
    if not isinstance(probe, list) or any(
            not isinstance(x, str) for x in probe) \
            or sorted(probe) != sorted(nomes) or len(probe) != len(nomes):
        erros.append("ordem_probe deve ser permutacao exata dos filhos")
        return
    pos = {n: i for i, n in enumerate(probe)}
    for nome, f in por_nome.items():
        deps = f.get("depende_de")
        for d in deps if isinstance(deps, list) else []:
            if d in pos and pos[d] >= pos[nome]:
                erros.append(f"ordem_probe viola dependencia {d} antes "
                             f"de {nome}")
    if remocao != list(reversed(probe)):
        erros.append("ordem_remocao deve ser o inverso exato de ordem_probe")


def _validar_resumo(desenho, por_nome, erros):
    resumo = desenho["resumo"]
    if not _chaves(resumo, RESUMO_KEYS, "desenho.resumo", erros):
        return
    filhos = list(por_nome.values())
    esperado = {
        "total": len(filhos),
        "com_irq": sum(1 for f in filhos if f.get("irq") is not None),
        "com_janela": sum(1 for f in filhos if f.get("janela") is not None),
        "bytes_janelas": sum(
            f["janela"]["size"] for f in filhos
            if isinstance(f.get("janela"), dict)
            and _is_int(f["janela"].get("size"))),
    }
    for k, v in esperado.items():
        if not _is_int(resumo[k]) or resumo[k] != v:
            erros.append(f"resumo.{k} deve ser {v}")


def validate(doc):
    """Retorna lista de erros (vazia = forma valida, continua BLOCKED)."""
    erros = []
    if not isinstance(doc, dict):
        return ["documento deve ser objeto JSON"]
    _sem_float(doc, "$", erros)
    if not _chaves(doc, TOP_KEYS, "$", erros):
        return erros
    if doc["schema"] != SCHEMA:
        erros.append("schema divergente")
    if doc["lane"] != LANE:
        erros.append("lane divergente")
    if doc["kernel"] != KERNEL:
        erros.append("kernel divergente")
    if doc["soc"] != SOC:
        erros.append("soc divergente")
    # Travas do topo, sem excecao mesmo com desenho consistente.
    if doc["verdict"] != "BLOCKED":
        erros.append("verdict deve ser BLOCKED")
    if doc["authorizes"] is not False:
        erros.append("authorizes deve ser false (bool)")
    if doc["flashable"] is not False:
        erros.append("flashable deve ser false (bool)")
    if not _is_int(doc["hw_executado"]) or doc["hw_executado"] != 0:
        erros.append("hw_executado deve ser int 0")
    gates = doc["gates"]
    if _chaves(gates, set(GATES), "gates", erros):
        for g in GATES:
            if gates[g] != "NAO-RODADO":
                erros.append(f"gate {g} deve ser NAO-RODADO")
    claims = doc["claims"]
    if _chaves(claims, set(CLAIMS), "claims", erros):
        for c in CLAIMS:
            if claims[c] is not False:
                erros.append(f"claim {c} deve ser false (bool)")

    desenho = doc["desenho"]
    if not _chaves(desenho, DESENHO_KEYS, "desenho", erros):
        return erros
    estado = doc["estado"]
    if estado == "FILHOS_NULL":
        # Null honesto: nenhum pai/filho/ordem/resumo/proveniencia solto.
        for k in ("pai", "filhos", "ordem_probe", "ordem_remocao", "resumo"):
            if desenho[k] is not None:
                erros.append(f"FILHOS_NULL exige desenho.{k} null")
        if doc["proveniencia"] is not None:
            erros.append("FILHOS_NULL exige proveniencia null")
    elif estado == "DESENHO_SINTETICO":
        prov = doc["proveniencia"]
        if _chaves(prov, PROV_KEYS, "proveniencia", erros):
            # So forma sintetica apresenta cells nesta lane; extracao real
            # (vendor/hw73/binding/datasheet/hw66) e lane futura c/ fonte.
            if prov["fonte"] != "sintetico_forma" \
                    or prov["metodo"] != "desenho_forma":
                erros.append("proveniencia deve ser sintetico_forma/"
                             "desenho_forma (extracao real nao entra)")
            if not isinstance(prov["sha256"], str) \
                    or not SHA_RE.match(prov["sha256"]):
                erros.append("proveniencia.sha256 deve ser 64 hex minusculo")
        janela_pai, irq_total = _validar_pai(desenho["pai"], erros)
        por_nome = _validar_filhos(desenho["filhos"], janela_pai,
                                   irq_total, erros)
        if por_nome:
            _validar_ordens(desenho, por_nome, erros)
            _validar_resumo(desenho, por_nome, erros)
    else:
        erros.append("estado deve ser FILHOS_NULL ou DESENHO_SINTETICO")
    return erros


def _reject_const(v):
    raise ValueError(f"constante JSON proibida: {v}")


def _no_dup(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"chave JSON duplicada: {k}")
        obj[k] = v
    return obj


def load_strict(texto):
    return json.loads(texto, object_pairs_hook=_no_dup,
                      parse_constant=_reject_const)


def main(argv):
    if len(argv) != 2:
        print("uso: mfd11_checker.py <arquivo.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = load_strict(fh.read())
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura/JSON: {exc}")
        return 2
    erros = validate(doc)
    if erros:
        for e in erros:
            print(f"FAIL {e}")
        return 1
    print("PASS forma (BLOCKED, NAO-FLASHABLE, HW=0, authorizes=false)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
