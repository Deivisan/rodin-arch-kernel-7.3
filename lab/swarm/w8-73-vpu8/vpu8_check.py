#!/usr/bin/env python3
"""Checker fail-closed w8-73-vpu8 (stdlib).

PASS = somente a forma BLOCKED pinada: NAO-FLASHABLE, HW=0,
authorizes=false, zero flip/streaming/carga de firmware. Qualquer
comportamento de sessao/buffer/fence/recuperacao afirmado sem fonte
primaria do MT6899 reprova -- inclusive afirmar que NAO existe
(permitido=false, fence=false): ausencia tambem e afirmacao.
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import vpu8_model as m  # noqa: E402

TOP = {"lane", "kernel", "soc", "device", "verdict", "flashable",
       "authorizes", "hw_percent", "eixo", "herda", "legenda_null",
       "estados_sessao", "transicoes", "filas_buffer", "fences",
       "recuperacao_erro", "concorrencia",
       "regras_nao_transferencia", "travamento", "cobertura", "riscos"}
# Padroes montados sem literal proibido no fonte.
VAZAMENTO = [re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"),
             re.compile("/ho" + "me/"),
             re.compile(r"(?i)(senha|password|token|secret)\s*[:=]")]


class Erro(Exception):
    pass


def exige(cond, msg):
    if not cond:
        raise Erro(msg)


def chaves_exatas(obj, esperado, onde):
    exige(isinstance(obj, dict), f"{onde}: nao e objeto")
    exige(set(obj) == set(esperado),
          f"{onde}: chaves {sorted(obj)} != {sorted(esperado)}")


def bool_pinado(obj, campo, valor, onde):
    exige(type(obj[campo]) is bool and obj[campo] is valor,
          f"{onde}.{campo} deve ser {valor!r} (bool estrito)")


def celulas_null(obj, campos, onde):
    chaves_exatas(obj, campos, onde)
    for c in campos:
        exige(obj[c] is None, f"{onde}.{c} afirmado sem fonte: {obj[c]!r}")


def valida(d):
    chaves_exatas(d, TOP, "topo")
    exige(d["lane"] == m.LANE, "lane errada")
    exige(d["kernel"] == m.KERNEL, "kernel errado")
    exige(d["soc"] == m.SOC, "soc errado")
    exige(d["device"] == m.DEVICE, "device errado")
    exige(d["verdict"] == m.VERDICT, "verdict deve ser BLOCKED")
    exige(d["eixo"] == m.EIXO, "eixo errado")
    exige(d["herda"] == m.HERDA, "herda divergente")
    exige(d["legenda_null"] == m.LEGENDA_NULL, "legenda_null alterada")
    bool_pinado(d, "flashable", False, "topo")
    bool_pinado(d, "authorizes", False, "topo")
    exige(type(d["hw_percent"]) is int and d["hw_percent"] == 0,
          "hw_percent deve ser int 0 (bool nao vale)")

    estados = d["estados_sessao"]
    exige(isinstance(estados, list) and len(estados) == len(m.ESTADOS),
          "estados_sessao: contagem divergente")
    for item, nome in zip(estados, m.ESTADOS):
        chaves_exatas(item, ["estado", "prova", "evidencia_ref"], "estado")
        exige(item["estado"] == nome, f"estado fora de ordem: {nome}")
        exige(item["prova"] == "NAO-PROVADO", f"{nome}: prova afirmada")
        exige(item["evidencia_ref"] is None, f"{nome}: evidencia forjada")

    trans = d["transicoes"]
    exige(isinstance(trans, list) and len(trans) == len(m.TRANSICOES),
          "transicoes: contagem divergente (remover/adicionar afirma)")
    vistos = set()
    for item, (de, para) in zip(trans, m.TRANSICOES):
        chaves_exatas(item, m.TRANSICAO_CAMPOS, "transicao")
        exige((item["de"], item["para"]) == (de, para),
              f"transicao fora do canonico: {de}->{para}")
        exige((de, para) not in vistos, "transicao duplicada")
        vistos.add((de, para))
        for c in ("gatilho", "permitido", "timeout_ms", "evidencia_ref"):
            exige(item[c] is None,
                  f"transicao {de}->{para}.{c} afirmado sem fonte")

    chaves_exatas(d["filas_buffer"], m.FILAS, "filas_buffer")
    for fila in m.FILAS:
        celulas_null(d["filas_buffer"][fila], m.BUFFER_CAMPOS,
                     f"filas_buffer.{fila}")
    celulas_null(d["fences"], m.FENCE_CAMPOS, "fences")
    celulas_null(d["recuperacao_erro"], m.RECUPERACAO_CAMPOS,
                 "recuperacao_erro")
    celulas_null(d["concorrencia"], m.CONCORRENCIA_CAMPOS, "concorrencia")

    regras = d["regras_nao_transferencia"]
    exige(isinstance(regras, list) and len(regras) == len(m.REGRAS),
          "regras: contagem divergente")
    for item, (rid, texto) in zip(regras, m.REGRAS):
        chaves_exatas(item, ["id", "regra", "transferencia_permitida",
                             "evidencia_ref"], "regra")
        exige(item["id"] == rid and item["regra"] == texto,
              f"regra {rid} alterada")
        bool_pinado(item, "transferencia_permitida", False, rid)
        exige(item["evidencia_ref"] is None, f"{rid}: evidencia forjada")

    trav = d["travamento"]
    chaves_exatas(trav, ["flip_permitido", "ok_explicito_deivison",
                         "carregar_firmware", "executar_hw",
                         "bloco_unico", "acao_nomeada", "data_ok"],
                  "travamento")
    for c in ("flip_permitido", "ok_explicito_deivison",
              "carregar_firmware", "executar_hw"):
        bool_pinado(trav, c, False, "travamento")
    for c in ("bloco_unico", "acao_nomeada", "data_ok"):
        exige(trav[c] is None, f"travamento.{c} preenchido = OK forjado")

    esperado = m.cobertura_esperada()
    chaves_exatas(d["cobertura"], esperado.keys(), "cobertura")
    for c, v in esperado.items():
        exige(type(d["cobertura"][c]) is int and d["cobertura"][c] == v,
              f"cobertura.{c} != recomputado {v}")
    exige(d["riscos"] == m.RISCOS, "riscos divergentes")
    return esperado


def valida_texto(texto):
    for padrao in VAZAMENTO:
        exige(not padrao.search(texto),
              f"vazamento detectado: {padrao.pattern}")


def main(argv):
    if len(argv) != 2:
        print("uso: vpu8_check.py <inventario.json>", file=sys.stderr)
        return 2
    texto = pathlib.Path(argv[1]).read_text(encoding="utf-8")
    try:
        valida_texto(texto)
        cob = valida(json.loads(texto))
    except (Erro, json.JSONDecodeError) as exc:
        print(f"FAIL {argv[1]}: {exc}")
        return 1
    print(f"PASS BLOCKED {m.LANE}: {cob['total_perguntas']} perguntas, "
          f"HW=0, authorizes=false, NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
