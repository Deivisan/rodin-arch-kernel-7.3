#!/usr/bin/env python3
"""Checker sessao TEE fingerprint fail-closed — w7-73-fprint7 (7.3).

Eixo novo: sessao (maquina de estados, canal TEE, quadro SPI,
anti-replay, lockout/backoff, timeouts), nao descricao do sensor
(w1) nem sequenciamento power/IRQ (w3). Cadastro (enroll) so com OK
explicito do dono — nesta lane NUNCA: autorizado=false e nenhum
estado de cadastro na maquina. Matriz canonica NAO_EXTRAIDO (null
honesto); fixtures EXTRAIDO sao sinteticas de forma, nao medicao.

Travas do topo inviolaveis: verdict=BLOCKED, authorizes=false,
flashable=false (NAO-FLASHABLE), hw_executado=0, gates=NAO-RODADO.
PASS de forma NAO autoriza flash, cadastro, captura, autenticacao,
acesso a device nem escrita no rodin. Qualquer duvida = FAIL.

Uso: fprint7_check.py <arquivo.json> [...] -> exit 0 se todos PASS,
1 se algum FAIL, 2 sem argumentos.
"""
import re
import sys
from pathlib import Path

from fprint7_io import carregar, sem_float, sem_proibido
from fprint7_regras import (
    ANTI_REPLAY, BYTES_POR_MS_MAX, CADASTRO, CANAL_TEE, COMANDOS_TEE,
    ESTADOS, FAMILIA, FONTES, FRAGMENTOS_MAX, GATES, JANELA_MAX,
    JANELA_MIN, KERNEL, LANE, LOCKOUT, LOCKOUT_BASE_MAX,
    LOCKOUT_BASE_MIN, LOCKOUT_MAX_TETO, MAQUINA, METODOS, NONCE_BITS,
    OPERACAO_MS_MAX, OPERACAO_MS_MIN, PAYLOAD_MAX, PAYLOAD_MIN, PROV,
    QUADRO_SPI, QUADRO_TOTAL_MAX, SCHEMA, SESSAO, SESSAO_MS_MAX,
    SESSAO_MS_MIN, SPI_MS_MAX, SPI_MS_MIN, TENTATIVAS_MAX,
    TENTATIVAS_MIN, TIMEOUTS, TRANSICOES, TRANSPORTE, Falha,
)

SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def _int(v, nome, minimo=None, maximo=None):
    if isinstance(v, bool) or not isinstance(v, int):
        raise Falha(f"{nome}: inteiro obrigatorio (bool/float proibidos), veio {v!r}")
    if minimo is not None and v < minimo:
        raise Falha(f"{nome}: {v} < minimo {minimo}")
    if maximo is not None and v > maximo:
        raise Falha(f"{nome}: {v} > maximo {maximo}")
    return v


def _bool(v, nome):
    if not isinstance(v, bool):
        raise Falha(f"{nome}: bool obrigatorio, veio {v!r}")
    return v


def _chaves(obj, esperado, nome):
    if not isinstance(obj, dict):
        raise Falha(f"{nome}: objeto obrigatorio, veio {type(obj).__name__}")
    if set(obj) != esperado:
        raise Falha(f"{nome}: chaves {sorted(obj)} != {sorted(esperado)}")


def validar(doc):
    """Levanta Falha na primeira violacao; retorna None se PASS de forma."""
    sem_float(doc)
    _chaves(doc, {"schema", "lane", "kernel", "verdict", "authorizes",
                  "flashable", "hw_executado", "gates", "sessao",
                  "proveniencia"}, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema {doc['schema']!r} != {SCHEMA!r}")
    if doc["lane"] != LANE or doc["kernel"] != KERNEL:
        raise Falha("lane/kernel divergentes de w7-73-fprint7/7.3")
    if doc["verdict"] != "BLOCKED":
        raise Falha(f"verdict {doc['verdict']!r} != BLOCKED (fail-closed)")
    if doc["authorizes"] is not False:
        raise Falha("authorizes tem de ser false (fail-closed)")
    if doc["flashable"] is not False:
        raise Falha("flashable tem de ser false: NAO-FLASHABLE")
    if doc["hw_executado"] != 0 or isinstance(doc["hw_executado"], bool):
        raise Falha("hw_executado tem de ser 0 (HW0 nesta lane)")
    _chaves(doc["gates"], set(GATES), "gates")
    for g in GATES:
        if doc["gates"][g] != "NAO-RODADO":
            raise Falha(f"gate {g}={doc['gates'][g]!r}: so NAO-RODADO nesta lane")
    sem_proibido(doc)

    s = doc["sessao"]
    _chaves(s, SESSAO, "sessao")
    estado = s["estado"]
    if estado not in ("NAO_EXTRAIDO", "EXTRAIDO"):
        raise Falha(f"sessao.estado {estado!r} invalido")
    campos = sorted(SESSAO - {"estado"})
    if estado == "NAO_EXTRAIDO":
        for c in campos:
            if s[c] is not None:
                raise Falha(f"NAO_EXTRAIDO mas sessao.{c}={s[c]!r} (null honesto)")
        if doc["proveniencia"] is not None:
            raise Falha("NAO_EXTRAIDO nao tem proveniencia (sem dado, sem fonte)")
        return
    for c in campos:
        if s[c] is None:
            raise Falha(f"EXTRAIDO mas sessao.{c} e null (parcial = FAIL)")
    if s["dados_biometricos"] != "NENHUM":
        raise Falha("dados_biometricos tem de ser NENHUM neste manifesto")
    if s["familia"] != FAMILIA:
        raise Falha(f"familia {s['familia']!r} != {FAMILIA!r} (contexto da lane)")
    if s["transporte"] != TRANSPORTE:
        raise Falha(f"transporte {s['transporte']!r} != {TRANSPORTE!r} (SPI+TEE)")

    # Cadastro: so com OK explicito do dono; nesta lane, nunca. As tres
    # travas juntas — autorizado, exigencia de OK e ausencia de estado.
    cad = s["cadastro"]
    _chaves(cad, CADASTRO, "cadastro")
    if cad["autorizado"] is not False:
        raise Falha("cadastro.autorizado tem de ser false (sem OK explicito, nunca)")
    if cad["requer_ok_explicito"] is not True:
        raise Falha("cadastro.requer_ok_explicito tem de ser true")
    if cad["estado_na_maquina"] is not False:
        raise Falha("cadastro.estado_na_maquina tem de ser false nesta lane")

    maq = s["maquina"]
    _chaves(maq, MAQUINA, "maquina")
    if maq["estados"] != ESTADOS:
        raise Falha(f"maquina.estados {maq['estados']!r} != canonicos {ESTADOS!r} "
                    "(sem estado de cadastro)")
    if maq["transicoes"] != TRANSICOES:
        raise Falha("maquina.transicoes divergem das canonicas "
                    "(sem atalho p/ cadastro, erro so sai desligando)")
    if maq["estado_inicial"] != "desligado":
        raise Falha("maquina.estado_inicial tem de ser desligado")
    if maq["saida_bloqueio"] != "expiracao_lockout":
        raise Falha("maquina.saida_bloqueio tem de ser expiracao_lockout "
                    "(bloqueio nao se contorna por comando)")

    tee = s["canal_tee"]
    _chaves(tee, CANAL_TEE, "canal_tee")
    if tee["requerido"] is not True:
        raise Falha("canal_tee.requerido tem de ser true (SPI+TEE)")
    if tee["ta_estado"] != "EXTRAIDO":
        raise Falha("canal_tee.ta_estado tem de ser EXTRAIDO (sem TA, sem sessao)")
    if tee["sessao_unica"] is not True:
        raise Falha("canal_tee.sessao_unica tem de ser true (sessoes paralelas = FAIL)")
    if tee["comandos"] != COMANDOS_TEE:
        raise Falha(f"canal_tee.comandos {tee['comandos']!r} != permitidos "
                    f"{COMANDOS_TEE!r} (so ciclo de vida/presenca)")
    if tee["payload_claro"] is not False:
        raise Falha("canal_tee.payload_claro tem de ser false (nada em claro)")

    q = s["quadro_spi"]
    _chaves(q, QUADRO_SPI, "quadro_spi")
    payload = _int(q["max_payload_bytes"], "quadro_spi.max_payload_bytes",
                   PAYLOAD_MIN, PAYLOAD_MAX)
    frag = _bool(q["fragmentacao"], "quadro_spi.fragmentacao")
    fragmentos = _int(q["max_fragmentos"], "quadro_spi.max_fragmentos",
                      1, FRAGMENTOS_MAX)
    if frag and fragmentos < 2:
        raise Falha("fragmentacao=true exige max_fragmentos >= 2")
    if not frag and fragmentos != 1:
        raise Falha("fragmentacao=false exige max_fragmentos=1")
    if payload * fragmentos > QUADRO_TOTAL_MAX:
        raise Falha(f"quadro total {payload * fragmentos}B > teto "
                    f"{QUADRO_TOTAL_MAX}B (payload x fragmentos)")
    if q["integridade"] != "autenticada":
        raise Falha("quadro_spi.integridade tem de ser autenticada")
    if q["ordem_bytes"] not in ("little_endian", "big_endian"):
        raise Falha(f"quadro_spi.ordem_bytes {q['ordem_bytes']!r} invalida")

    ar = s["anti_replay"]
    _chaves(ar, ANTI_REPLAY, "anti_replay")
    if ar["nonce_bits"] not in NONCE_BITS or isinstance(ar["nonce_bits"], bool):
        raise Falha(f"anti_replay.nonce_bits {ar['nonce_bits']!r} fora de {NONCE_BITS}")
    if ar["nonce_monotonico"] is not True:
        raise Falha("anti_replay.nonce_monotonico tem de ser true")
    if ar["reuso"] != "rejeitar":
        raise Falha("anti_replay.reuso tem de ser rejeitar (nonce reusado = replay)")
    _int(ar["janela"], "anti_replay.janela", JANELA_MIN, JANELA_MAX)

    lk = s["lockout"]
    _chaves(lk, LOCKOUT, "lockout")
    tentativas = _int(lk["max_tentativas"], "lockout.max_tentativas",
                      TENTATIVAS_MIN, TENTATIVAS_MAX)
    base = _int(lk["base_ms"], "lockout.base_ms",
                LOCKOUT_BASE_MIN, LOCKOUT_BASE_MAX)
    maximo = _int(lk["max_ms"], "lockout.max_ms", base, LOCKOUT_MAX_TETO)
    if lk["backoff"] != "exponencial":
        raise Falha("lockout.backoff tem de ser exponencial")
    # Backoff tem de caber: o teto nao pode truncar a progressao antes
    # da ultima tentativa (lockout que para de crescer e contornavel).
    necessario = base << max(0, tentativas - 2)
    if maximo < necessario:
        raise Falha(f"lockout.max_ms {maximo} < {necessario} exigido pelo "
                    f"backoff exponencial ({tentativas} tentativas, base {base}ms)")
    if lk["reset_apos_sucesso"] is not True:
        raise Falha("lockout.reset_apos_sucesso tem de ser true")
    if lk["persiste_reboot"] is not True:
        raise Falha("lockout.persiste_reboot tem de ser true "
                    "(reboot nao zera lockout)")

    t = s["timeouts"]
    _chaves(t, TIMEOUTS, "timeouts")
    spi_ms = _int(t["spi_transfer_ms"], "timeouts.spi_transfer_ms",
                  SPI_MS_MIN, SPI_MS_MAX)
    operacao = _int(t["operacao_ms"], "timeouts.operacao_ms",
                    OPERACAO_MS_MIN, OPERACAO_MS_MAX)
    sessao_ms = _int(t["sessao_ms"], "timeouts.sessao_ms",
                     SESSAO_MS_MIN, SESSAO_MS_MAX)
    if not spi_ms < operacao < sessao_ms:
        raise Falha(f"timeouts fora de ordem spi({spi_ms}) < operacao"
                    f"({operacao}) < sessao({sessao_ms})")
    # Cruzamento quadro x timeout SPI: payload que nao cabe na vazao
    # de sanidade dentro do timeout e extracao incoerente.
    if payload > spi_ms * BYTES_POR_MS_MAX:
        raise Falha(f"max_payload_bytes {payload} nao cabe em "
                    f"spi_transfer_ms {spi_ms} (teto {BYTES_POR_MS_MAX}B/ms)")
    # Cruzamento timeout x lockout: uma operacao nao pode durar mais
    # que o primeiro bloqueio (senao o lockout nasce vencido).
    if operacao > base:
        raise Falha(f"timeouts.operacao_ms {operacao} > lockout.base_ms {base}")

    prov = doc["proveniencia"]
    _chaves(prov, PROV, "proveniencia")
    fonte = prov["fonte"]
    if fonte not in FONTES:
        raise Falha(f"fonte {fonte!r} desconhecida")
    if not FONTES[fonte]:
        if fonte == "binding":
            raise Falha("binding e schema, nunca fonte de dado de placa")
        raise Falha(f"fonte ausente ({fonte}) nao apresenta dado hoje")
    if prov["metodo"] != METODOS[fonte]:
        raise Falha(f"metodo {prov['metodo']!r} nao casa com fonte {fonte!r}")
    if not isinstance(prov["sha256"], str) or not SHA_RE.match(prov["sha256"]):
        raise Falha("sha256 tem de ser 64 hex minusculo")


def main(argv):
    if len(argv) < 2:
        print("uso: fprint7_check.py <arquivo.json> [...]", file=sys.stderr)
        return 2
    rc = 0
    for nome in argv[1:]:
        try:
            validar(carregar(Path(nome).read_text(encoding="utf-8")))
        except (Falha, OSError) as e:
            print(f"FAIL {nome}: {e}")
            rc = 1
        else:
            print(f"PASS {nome}")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
