#!/usr/bin/env python3
"""Checker fingerprint fail-closed — lane w1-73-fprint (kernel 7.3, rodin).

Offline, stdlib apenas. Valida FORMA de uma descricao de sensor de
impressao digital (vendor/compatible, barramento SPI xor I2C, GPIOs,
IRQ, alimentacao, TEE/MiTEE, proveniencia); nao afirma vendor, reg,
GPIO nem tensao reais do rodin. A matriz canonica e NAO_EXTRAIDO
(tudo null): o overlay vendor de fingerprint nao esta no material
consultado nesta lane, logo nenhum dado e inventado. Qualquer
duvida = FAIL.

Privacidade: este manifesto nunca carrega dado biometrico. Template,
minutiae, imagem do dedo, enroll/captura, caminho /dev/*, ioctl e
conteudo base64 em qualquer chave/valor sao FAIL; em EXTRAIDO,
dados_biometricos tem de ser exatamente "NENHUM".

Travas do topo (inviolaveis, mesmo com dado completo e consistente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Dado completo NAO autoriza flash,
merge, escrita no rodin nem operacao biometrica.

Uso: check_fprint.py <arquivo.json> [...]  -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w1-73-fprint/sensor/v1"
LANE = "w1-73-fprint"
KERNEL = "7.3"
# Allowlist de FORMA apenas: nao afirma qual vendor equipa o rodin.
VENDORS = ("goodix", "egis", "silead", "focaltech")
BARRAMENTOS = ("spi", "i2c")
IRQ_TRIGGERS = ("rising", "falling", "level_high", "level_low")
FONTES = {  # fonte de proveniencia -> pode apresentar dado hoje?
    "vendor": True,     # overlay/recibo do vendor
    "hw66": True,       # medido no 6.6 (nao transfere sozinho p/ 7.3)
    "binding": False,   # binding e schema, nunca dado de placa
    "datasheet": False, # datasheet do sensor ausente nesta lane
    "hw73": False,      # medicao HW 7.3 ausente (HW=0)
}
METODOS = {"vendor": "extracao_overlay", "hw66": "medicao_hw66"}
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "sensor", "proveniencia"}
SENSOR = {"estado", "vendor", "compatible", "barramento", "spi", "i2c",
          "gpios", "irq_trigger", "alimentacao", "tee",
          "dados_biometricos"}
SPI = {"cs", "max_freq_hz", "mode"}
I2C = {"endereco"}
GPIOS = {"irq", "reset", "power"}
GPIO = {"controlador", "linha"}
ALIMENTACAO = {"vdd_uv", "vio_uv"}
TEE = {"requerido", "mitee_estado", "ta_uuid"}
PROV = {"fonte", "metodo", "sha256"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
COMPAT_RE = re.compile(r"^([a-z][a-z0-9]*),([a-z0-9][a-z0-9_-]*)$")
CTRL_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
# Tetos/faixas de sanidade do checker (politica de forma, nao dado
# do sensor): SPI de fingerprint acima de 20 MHz ou trilho fora de
# 1,65..3,6 V e tratado como erro de extracao ate prova em contrario.
SPI_FREQ_MIN, SPI_FREQ_MAX = 100_000, 20_000_000
UV_MIN, UV_MAX = 1_650_000, 3_600_000
PROIBIDOS = ("template", "minutiae", "raw_image", "imagem_dedo",
             "capture_image", "enroll", "ioctl", "/dev/", "base64")


class Falha(Exception):
    pass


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


def _sem_float(obj, caminho="$"):
    if isinstance(obj, float):
        raise Falha(f"float proibido em {caminho}: {obj!r}")
    if isinstance(obj, dict):
        for k, v in obj.items():
            _sem_float(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _sem_float(v, f"{caminho}[{i}]")


def _sem_proibido(obj, caminho="$"):
    """Nenhum dado/operacao biometrica neste manifesto, em nivel algum."""
    if isinstance(obj, str):
        baixo = obj.lower()
        for token in PROIBIDOS:
            if token in baixo:
                raise Falha("conteudo biometrico/operacao proibida "
                            f"({token!r}) em {caminho}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _sem_proibido(k, f"{caminho}.<chave>")
            _sem_proibido(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _sem_proibido(v, f"{caminho}[{i}]")


def validar(doc):
    """Levanta Falha na primeira violacao; retorna None se PASS de forma."""
    _sem_float(doc)
    _chaves(doc, TOPO, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema {doc['schema']!r} != {SCHEMA!r}")
    if doc["lane"] != LANE or doc["kernel"] != KERNEL:
        raise Falha("lane/kernel divergentes de w1-73-fprint/7.3")
    # Travas do topo: fail-closed, sem excecao por dado completo.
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
    _sem_proibido(doc)

    sensor = doc["sensor"]
    _chaves(sensor, SENSOR, "sensor")
    estado = sensor["estado"]
    if estado not in ("NAO_EXTRAIDO", "EXTRAIDO"):
        raise Falha(f"sensor.estado {estado!r} invalido")
    campos = sorted(SENSOR - {"estado"})
    if estado == "NAO_EXTRAIDO":
        for c in campos:
            if sensor[c] is not None:
                raise Falha(f"NAO_EXTRAIDO mas sensor.{c}={sensor[c]!r} (null honesto)")
        if doc["proveniencia"] is not None:
            raise Falha("NAO_EXTRAIDO nao tem proveniencia (sem dado, sem fonte)")
        return
    # EXTRAIDO: tudo presente ou FAIL (parcial nao e estado nesta lane),
    # exceto o sub-objeto do barramento nao usado, que tem de ser null.
    for c in campos:
        if c in ("spi", "i2c"):
            continue
        if sensor[c] is None:
            raise Falha(f"EXTRAIDO mas sensor.{c} e null (parcial = FAIL)")
    if sensor["dados_biometricos"] != "NENHUM":
        raise Falha("dados_biometricos tem de ser NENHUM neste manifesto")

    vendor = sensor["vendor"]
    if vendor not in VENDORS:
        raise Falha(f"vendor {vendor!r} fora da allowlist de forma {VENDORS}")
    compat = sensor["compatible"]
    m = COMPAT_RE.match(compat) if isinstance(compat, str) else None
    if not m:
        raise Falha(f"compatible {compat!r} fora do formato vendor,modelo")
    if m.group(1) != vendor:
        raise Falha(f"compatible prefixo {m.group(1)!r} diverge do vendor {vendor!r}")

    barramento = sensor["barramento"]
    if barramento not in BARRAMENTOS:
        raise Falha(f"barramento {barramento!r} fora de {BARRAMENTOS}")
    outro = "i2c" if barramento == "spi" else "spi"
    if sensor[barramento] is None or sensor[outro] is not None:
        raise Falha(f"barramento {barramento} exige {barramento} presente "
                    f"e {outro} null (SPI xor I2C)")
    if barramento == "spi":
        spi = sensor["spi"]
        _chaves(spi, SPI, "spi")
        _int(spi["cs"], "spi.cs", 0, 3)
        _int(spi["max_freq_hz"], "spi.max_freq_hz", SPI_FREQ_MIN, SPI_FREQ_MAX)
        _int(spi["mode"], "spi.mode", 0, 3)
    else:
        i2c = sensor["i2c"]
        _chaves(i2c, I2C, "i2c")
        # 0x00..0x07 e 0x78..0x7f sao reservados no barramento I2C.
        _int(i2c["endereco"], "i2c.endereco", 0x08, 0x77)

    gpios = sensor["gpios"]
    _chaves(gpios, GPIOS, "gpios")
    vistos = set()
    for nome in sorted(GPIOS):
        g = gpios[nome]
        _chaves(g, GPIO, f"gpios.{nome}")
        ctrl = g["controlador"]
        if not isinstance(ctrl, str) or not CTRL_RE.match(ctrl):
            raise Falha(f"gpios.{nome}.controlador {ctrl!r} invalido")
        linha = _int(g["linha"], f"gpios.{nome}.linha", 0, 511)
        if (ctrl, linha) in vistos:
            raise Falha(f"gpio duplicado {ctrl}:{linha} (irq/reset/power distintos)")
        vistos.add((ctrl, linha))
    if sensor["irq_trigger"] not in IRQ_TRIGGERS:
        raise Falha(f"irq_trigger {sensor['irq_trigger']!r} fora de {IRQ_TRIGGERS}")

    alim = sensor["alimentacao"]
    _chaves(alim, ALIMENTACAO, "alimentacao")
    vdd = _int(alim["vdd_uv"], "alimentacao.vdd_uv", UV_MIN, UV_MAX)
    vio = _int(alim["vio_uv"], "alimentacao.vio_uv", UV_MIN, UV_MAX)
    if vio > vdd:
        raise Falha(f"vio_uv {vio} > vdd_uv {vdd} (trilho de IO acima do analogico)")

    tee = sensor["tee"]
    _chaves(tee, TEE, "tee")
    requerido = _bool(tee["requerido"], "tee.requerido")
    if requerido:
        if tee["mitee_estado"] != "EXTRAIDO":
            raise Falha("tee.requerido=true exige mitee_estado=EXTRAIDO "
                        "(sem TEE extraido, sem sensor)")
        if not isinstance(tee["ta_uuid"], str) or not UUID_RE.match(tee["ta_uuid"]):
            raise Falha("tee.ta_uuid tem de ser UUID minusculo canonico")
    else:
        if tee["mitee_estado"] != "NAO_APLICAVEL" or tee["ta_uuid"] is not None:
            raise Falha("tee.requerido=false exige mitee_estado=NAO_APLICAVEL "
                        "e ta_uuid null")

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


def carregar(texto):
    """JSON estrito: chave duplicada e constante nao-JSON sao FAIL."""
    def hook(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Falha(f"chave duplicada no JSON: {k!r}")
            obj[k] = v
        return obj
    try:
        return json.loads(texto, object_pairs_hook=hook,
                          parse_constant=lambda c: (_ for _ in ()).throw(
                              Falha(f"constante proibida: {c}")))
    except Falha:
        raise
    except Exception as e:  # JSON invalido = FAIL, nunca PASS
        raise Falha(f"JSON invalido: {e}") from e


def main(argv):
    if len(argv) < 2:
        print("uso: check_fprint.py <arquivo.json> [...]", file=sys.stderr)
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
