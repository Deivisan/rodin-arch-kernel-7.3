#!/usr/bin/env python3
"""Checker fail-closed do desenho Goodix SPI+TEE (w12-73-fprint12).

Valida forma/coerência do desenho de fronteiras. PASS de forma não
autoriza cadastro, captura, autenticação, flash nem acesso a device:
verdict continua BLOCKED, authorizes=false, HW=0.
CLI: exit 0 = forma OK, 1 = FAIL de forma, 2 = uso/IO.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fprint12_io import ErroFormato, carregar, varrer_proibidos  # noqa: E402
from fprint12_regras import (  # noqa: E402
    ABI_KEYS, AUDITORIA_KEYS, CADASTRO_KEYS, CAMADA_KEYS, COMANDOS_ABI,
    DATA_KEYS, ERROS_ABI, EVENTOS_AUDITORIA, FAMILIA, FONTES_OK,
    FRONTEIRA_KEYS, GATE_OK, GATES, KERNEL, KILL_KEYS, KU_KEYS, LANE,
    MATRIZ_CAMADAS, MAX_DEDOS_MAX, MAX_DEDOS_MIN, MAX_PAYLOAD_MAX,
    MAX_PAYLOAD_MIN, PROVENIENCIA_KEYS, RETENCAO_MAX, RETENCAO_MIN,
    SCHEMA, SPI_KEYS, TA_KEYS, TIMEOUT_OK_MAX, TIMEOUT_OK_MIN,
    TIMEOUT_OP_MAX, TIMEOUT_OP_MIN, TOP_KEYS, TRANSPORTE, UT_KEYS,
    VERSAO_TA_MAX, VERSAO_TA_MIN,
)

_SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def _chaves(obj, esperado, nome, motivos):
    if not isinstance(obj, dict):
        motivos.append(f"{nome}: nao e objeto")
        return False
    if set(obj) != set(esperado):
        motivos.append(
            f"{nome}: chaves divergentes "
            f"(extra={sorted(set(obj) - set(esperado))} "
            f"faltando={sorted(set(esperado) - set(obj))})")
        return False
    return True


def _bool(obj, chave, esperado, nome, motivos):
    valor = obj.get(chave)
    if valor is not esperado:
        motivos.append(f"{nome}.{chave}: esperado {esperado}, veio {valor!r}")


def _int_faixa(obj, chave, minimo, maximo, nome, motivos):
    valor = obj.get(chave)
    if type(valor) is not int:  # bool/float/str não passam como int
        motivos.append(f"{nome}.{chave}: nao e int ({valor!r})")
        return None
    if not minimo <= valor <= maximo:
        motivos.append(f"{nome}.{chave}: fora da faixa {minimo}..{maximo}")
        return None
    return valor


def _topo(doc, motivos):
    if doc.get("schema") != SCHEMA:
        motivos.append("schema divergente")
    if doc.get("lane") != LANE:
        motivos.append("lane divergente")
    if doc.get("kernel") != KERNEL:
        motivos.append("kernel divergente")
    if doc.get("verdict") != "BLOCKED":
        motivos.append("verdict: esperado BLOCKED")
    if doc.get("authorizes") is not False:
        motivos.append("authorizes: esperado false")
    if doc.get("flashable") is not False:
        motivos.append("flashable: esperado false")
    if type(doc.get("hw_executado")) is not int or doc["hw_executado"] != 0:
        motivos.append("hw_executado: esperado 0")
    gates = doc.get("gates")
    if _chaves(gates, set(GATES), "gates", motivos):
        for gate in GATES:
            if gates[gate] != GATE_OK:
                motivos.append(f"gates.{gate}: esperado {GATE_OK}")


def _camadas(camadas, motivos):
    if not _chaves(camadas, set(MATRIZ_CAMADAS), "camadas", motivos):
        return
    for nome, esperado in MATRIZ_CAMADAS.items():
        camada = camadas[nome]
        if not _chaves(camada, CAMADA_KEYS, f"camadas.{nome}", motivos):
            continue
        for chave, valor in esperado.items():
            _bool(camada, chave, valor, f"camadas.{nome}", motivos)
    # Unicidade das capacidades sensíveis (defesa em profundidade,
    # mesmo se a matriz acima já pegou a divergência).
    for chave in ("acessa_spi", "acessa_tee", "decisao_autenticacao",
                  "armazenamento_biometrico", "gerencia_gate_cadastro"):
        donos = [n for n, c in camadas.items()
                 if isinstance(c, dict) and c.get(chave) is True]
        if len(donos) != 1:
            motivos.append(f"camadas: {chave} exige exatamente um dono")


def _fronteiras(fronteiras, motivos):
    if not _chaves(fronteiras, FRONTEIRA_KEYS, "fronteiras", motivos):
        return None
    ku = fronteiras["kernel_userspace"]
    max_payload = None
    if _chaves(ku, KU_KEYS, "fronteiras.kernel_userspace", motivos):
        if ku["canal"] != "chardev_opaco":
            motivos.append("fronteiras.kernel_userspace.canal divergente")
        _bool(ku, "payload_claro", False, "fronteiras.kernel_userspace", motivos)
        _bool(ku, "valida_tamanho", True, "fronteiras.kernel_userspace", motivos)
        _bool(ku, "valida_origem", True, "fronteiras.kernel_userspace", motivos)
        max_payload = _int_faixa(ku, "max_payload_bytes", MAX_PAYLOAD_MIN,
                                 MAX_PAYLOAD_MAX,
                                 "fronteiras.kernel_userspace", motivos)
    ut = fronteiras["userspace_tee"]
    if _chaves(ut, UT_KEYS, "fronteiras.userspace_tee", motivos):
        if ut["canal"] != "sessao_tee":
            motivos.append("fronteiras.userspace_tee.canal divergente")
        _bool(ut, "payload_claro", False, "fronteiras.userspace_tee", motivos)
        _bool(ut, "autenticacao_mutua", True, "fronteiras.userspace_tee", motivos)
        _bool(ut, "sessao_unica", True, "fronteiras.userspace_tee", motivos)
    spi = fronteiras["spi_fisico"]
    if _chaves(spi, SPI_KEYS, "fronteiras.spi_fisico", motivos):
        _bool(spi, "quadro_opaco", True, "fronteiras.spi_fisico", motivos)
        _bool(spi, "payload_claro", False, "fronteiras.spi_fisico", motivos)
        if spi["integridade"] != "autenticada":
            motivos.append("fronteiras.spi_fisico.integridade divergente")
    return max_payload


def _cadastro_gate(gate, motivos):
    if not _chaves(gate, CADASTRO_KEYS, "cadastro_gate", motivos):
        return None
    # Travas do cadastro: desenho apenas, nunca autorizado nesta lane.
    _bool(gate, "desenho_apenas", True, "cadastro_gate", motivos)
    _bool(gate, "requer_ok_explicito", True, "cadastro_gate", motivos)
    _bool(gate, "autorizado", False, "cadastro_gate", motivos)
    _bool(gate, "ok_explicito_registrado", False, "cadastro_gate", motivos)
    _bool(gate, "presenca_fisica_requerida", True, "cadastro_gate", motivos)
    _bool(gate, "apagamento_requer_ok_explicito", True, "cadastro_gate", motivos)
    _bool(gate, "comando_na_abi", False, "cadastro_gate", motivos)
    timeout = _int_faixa(gate, "timeout_ok_ms", TIMEOUT_OK_MIN,
                         TIMEOUT_OK_MAX, "cadastro_gate", motivos)
    _int_faixa(gate, "max_dedos", MAX_DEDOS_MIN, MAX_DEDOS_MAX,
               "cadastro_gate", motivos)
    return timeout


def _abi(abi, motivos):
    if not _chaves(abi, ABI_KEYS, "abi", motivos):
        return None
    _int_faixa(abi, "versao_major", 1, 9, "abi", motivos)
    _int_faixa(abi, "versao_minor", 0, 99, "abi", motivos)
    if abi["compatibilidade"] != "retrocompativel":
        motivos.append("abi.compatibilidade divergente")
    _bool(abi, "quebra_requer_major", True, "abi", motivos)
    timeout = _int_faixa(abi, "timeout_operacao_ms", TIMEOUT_OP_MIN,
                         TIMEOUT_OP_MAX, "abi", motivos)
    if abi["comandos"] != COMANDOS_ABI:
        motivos.append("abi.comandos divergentes (sem comando de cadastro)")
    if abi["erros"] != ERROS_ABI:
        motivos.append("abi.erros divergentes")
    return timeout


def _atualizacao_ta(ta, motivos):
    if not _chaves(ta, TA_KEYS, "atualizacao_ta", motivos):
        return
    _bool(ta, "assinatura_obrigatoria", True, "atualizacao_ta", motivos)
    _bool(ta, "anti_rollback", True, "atualizacao_ta", motivos)
    _bool(ta, "downgrade_permitido", False, "atualizacao_ta", motivos)
    if ta["canal"] != "assinado":
        motivos.append("atualizacao_ta.canal divergente")
    versao = _int_faixa(ta, "versao_ta", VERSAO_TA_MIN, VERSAO_TA_MAX,
                        "atualizacao_ta", motivos)
    minima = _int_faixa(ta, "versao_minima_segura", VERSAO_TA_MIN,
                        VERSAO_TA_MAX, "atualizacao_ta", motivos)
    if versao is not None and minima is not None and minima > versao:
        motivos.append("atualizacao_ta: minima segura acima da versao do TA")


def _auditoria(auditoria, motivos):
    if not _chaves(auditoria, AUDITORIA_KEYS, "auditoria", motivos):
        return
    if auditoria["eventos"] != EVENTOS_AUDITORIA:
        motivos.append("auditoria.eventos divergentes")
    _bool(auditoria, "registra_biometria", False, "auditoria", motivos)
    _bool(auditoria, "registra_resultado", True, "auditoria", motivos)
    _bool(auditoria, "hash_encadeado", True, "auditoria", motivos)
    _int_faixa(auditoria, "retencao_dias", RETENCAO_MIN, RETENCAO_MAX,
               "auditoria", motivos)


def _kill_switch(kill, motivos):
    if not _chaves(kill, KILL_KEYS, "kill_switch", motivos):
        return
    _bool(kill, "presente", True, "kill_switch", motivos)
    _bool(kill, "desliga_spi", True, "kill_switch", motivos)
    _bool(kill, "desliga_sessao_tee", True, "kill_switch", motivos)
    if kill["estado_padrao"] != "desligado":
        motivos.append("kill_switch.estado_padrao divergente")
    _bool(kill, "reativacao_requer_ok_explicito", True, "kill_switch", motivos)


def _proveniencia(prov, motivos):
    if not _chaves(prov, PROVENIENCIA_KEYS, "proveniencia", motivos):
        return
    fonte = prov["fonte"]
    if fonte not in FONTES_OK:
        motivos.append(f"proveniencia.fonte nao apresenta dado: {fonte!r}")
    elif prov["metodo"] != FONTES_OK[fonte]:
        motivos.append("proveniencia.metodo divergente da fonte")
    if not isinstance(prov["sha256"], str) or not _SHA_RE.match(prov["sha256"]):
        motivos.append("proveniencia.sha256 invalido")


def validar(doc):
    """Devolve lista de motivos de FAIL (vazia = forma OK, segue BLOCKED)."""
    if not isinstance(doc, dict):
        return ["documento: nao e objeto"]
    motivos = varrer_proibidos(doc)
    if not _chaves(doc, TOP_KEYS, "topo", motivos):
        return motivos
    _topo(doc, motivos)
    estado = doc["estado"]
    if estado == "NAO_EXTRAIDO":
        for chave in DATA_KEYS:
            if doc[chave] is not None:
                motivos.append(f"{chave}: dado solto em NAO_EXTRAIDO")
        return motivos
    if estado != "EXTRAIDO":
        motivos.append(f"estado divergente: {estado!r}")
        return motivos
    for chave in DATA_KEYS:
        if doc[chave] is None:
            motivos.append(f"{chave}: parcial em EXTRAIDO")
    if motivos and any("parcial" in m for m in motivos):
        return motivos
    if doc["familia"] != FAMILIA:
        motivos.append("familia divergente")
    if doc["transporte"] != TRANSPORTE:
        motivos.append("transporte divergente")
    if doc["dados_biometricos"] != "NENHUM":
        motivos.append("dados_biometricos: esperado NENHUM")
    _camadas(doc["camadas"], motivos)
    max_payload = _fronteiras(doc["fronteiras"], motivos)
    timeout_ok = _cadastro_gate(doc["cadastro_gate"], motivos)
    timeout_op = _abi(doc["abi"], motivos)
    _atualizacao_ta(doc["atualizacao_ta"], motivos)
    _auditoria(doc["auditoria"], motivos)
    _kill_switch(doc["kill_switch"], motivos)
    _proveniencia(doc["proveniencia"], motivos)
    # Consistência cruzada do desenho.
    if (timeout_ok is not None and timeout_op is not None
            and timeout_ok <= timeout_op):
        motivos.append("cruzado: janela do OK deve exceder timeout da operacao")
    if max_payload is not None and timeout_op is not None:
        # Vazão de sanidade do desenho (4 B/ms com overhead de fronteiras):
        # payload que não cabe no timeout da operação é incoerente.
        if max_payload > timeout_op * 4:
            motivos.append("cruzado: payload nao cabe no timeout da operacao")
    return motivos


def main(argv):
    if len(argv) != 2:
        print("uso: fprint12_check.py <manifesto.json>", file=sys.stderr)
        return 2
    try:
        doc = carregar(argv[1])
    except (OSError, ErroFormato) as exc:
        print(f"FAIL io/formato: {exc}", file=sys.stderr)
        return 2
    motivos = validar(doc)
    if motivos:
        for motivo in motivos:
            print(f"FAIL {motivo}")
        return 1
    print("OK forma (BLOCKED, authorizes=false, HW=0, NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
