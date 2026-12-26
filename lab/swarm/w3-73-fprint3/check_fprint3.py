#!/usr/bin/env python3
"""Checker fingerprint fail-closed — lane w3-73-fprint3 (kernel 7.3, rodin).

Terceira wave, angulo distinto da w1 (descricao do sensor:
vendor/barramento/GPIO/tensao/TEE). Aqui valida-se FORMA e
CONSISTENCIA CRUZADA do sequenciamento: ordem power-on/power-off,
pulso de reset e espera de pronto, IRQ x wakeup x suspend, bias
pinctrl default/sleep x trigger, runtime-PM x wake. Nao afirma
timing, polaridade, trigger nem bias reais do rodin: a matriz
canonica e NAO_EXTRAIDO (tudo null) porque nenhuma fonte de
sequenciamento foi extraida nesta lane. Qualquer duvida = FAIL.

Privacidade: nenhum dado/operacao biometrica neste manifesto
(template/minutiae/imagem/enroll/captura/ioctl//dev//base64 em
qualquer chave/valor = FAIL); em EXTRAIDO, dados_biometricos
tem de ser exatamente "NENHUM".

Travas do topo (inviolaveis, mesmo com sequencia completa e
consistente): verdict=BLOCKED, authorizes=false, flashable=false
(NAO-FLASHABLE), hw_executado=0, gates=NAO-RODADO. PASS de forma
NAO autoriza flash, merge, escrita no rodin, ligar o sensor,
suspend/resume em HW nem operacao biometrica.

Uso: check_fprint3.py <arquivo.json> [...] -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w3-73-fprint3/sequencia/v1"
LANE = "w3-73-fprint3"
KERNEL = "7.3"
# Ordem canonica de FORMA (politica do checker, nao sequencia medida):
# trilhos sobem vdd->vio com reset afirmado, reset libera, espera de
# pronto, IRQ por ultimo. Desligar e o espelho: IRQ primeiro (sem IRQ
# orfa sem alimentacao), reset afirma, trilhos descem vio->vdd.
POWER_ON = ["vdd_on", "vio_on", "reset_assert", "reset_release",
            "espera_pronto", "irq_enable"]
POWER_OFF = ["irq_disable", "reset_assert", "vio_off", "vdd_off"]
POLARIDADES = ("active_low", "active_high")
IRQ_TRIGGERS = ("rising", "falling", "level_high", "level_low")
# Bias coerente com o nivel de repouso da linha de IRQ.
BIAS_POR_TRIGGER = {"falling": "pull_up", "level_low": "pull_up",
                    "rising": "pull_down", "level_high": "pull_down"}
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
        "hw_executado", "gates", "sequencia", "proveniencia"}
SEQUENCIA = {"estado", "power_on", "power_off", "reset", "irq",
             "wakeup", "pinctrl", "runtime_pm", "dados_biometricos"}
RESET = {"polaridade", "pulso_us", "espera_pronto_us"}
IRQ = {"trigger", "wake_capable", "debounce_us"}
WAKEUP = {"habilitado", "fonte", "manter_vdd_suspend"}
PINCTRL = {"estado_default", "estado_sleep",
           "irq_bias_default", "irq_bias_sleep"}
RUNTIME_PM = {"autosuspend", "atraso_ms", "manter_irq_ativo"}
PROV = {"fonte", "metodo", "sha256"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
# Tetos/faixas de sanidade (politica de forma, nao timing do sensor):
# pulso/espera fora disto e tratado como erro de extracao (ex.: ms
# lido como us) ate prova em contrario.
PULSO_MIN, PULSO_MAX = 1, 100_000          # 1 us .. 100 ms
ESPERA_MIN, ESPERA_MAX = 1, 500_000        # 1 us .. 500 ms
TOTAL_MAX = 550_000                        # pulso+espera <= 550 ms
DEBOUNCE_MAX = 100_000                     # 0 .. 100 ms
ATRASO_MIN, ATRASO_MAX = 100, 60_000       # autosuspend 100 ms .. 60 s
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
        raise Falha("lane/kernel divergentes de w3-73-fprint3/7.3")
    # Travas do topo: fail-closed, sem excecao por sequencia completa.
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

    seq = doc["sequencia"]
    _chaves(seq, SEQUENCIA, "sequencia")
    estado = seq["estado"]
    if estado not in ("NAO_EXTRAIDO", "EXTRAIDO"):
        raise Falha(f"sequencia.estado {estado!r} invalido")
    campos = sorted(SEQUENCIA - {"estado"})
    if estado == "NAO_EXTRAIDO":
        for c in campos:
            if seq[c] is not None:
                raise Falha(f"NAO_EXTRAIDO mas sequencia.{c}={seq[c]!r} (null honesto)")
        if doc["proveniencia"] is not None:
            raise Falha("NAO_EXTRAIDO nao tem proveniencia (sem dado, sem fonte)")
        return
    # EXTRAIDO: tudo presente ou FAIL (parcial nao e estado nesta lane).
    for c in campos:
        if seq[c] is None:
            raise Falha(f"EXTRAIDO mas sequencia.{c} e null (parcial = FAIL)")
    if seq["dados_biometricos"] != "NENHUM":
        raise Falha("dados_biometricos tem de ser NENHUM neste manifesto")

    # Ordem exata, sem passo faltando/duplicado/reordenado: reordenar
    # (ex.: irq_enable antes de espera_pronto) e IRQ orfa em potencial.
    if seq["power_on"] != POWER_ON:
        raise Falha(f"power_on {seq['power_on']!r} != ordem canonica {POWER_ON!r}")
    if seq["power_off"] != POWER_OFF:
        raise Falha(f"power_off {seq['power_off']!r} != ordem canonica {POWER_OFF!r} "
                    "(irq_disable primeiro, trilhos vio->vdd)")

    reset = seq["reset"]
    _chaves(reset, RESET, "reset")
    if reset["polaridade"] not in POLARIDADES:
        raise Falha(f"reset.polaridade {reset['polaridade']!r} fora de {POLARIDADES}")
    pulso = _int(reset["pulso_us"], "reset.pulso_us", PULSO_MIN, PULSO_MAX)
    espera = _int(reset["espera_pronto_us"], "reset.espera_pronto_us",
                  ESPERA_MIN, ESPERA_MAX)
    if espera < pulso:
        raise Falha(f"espera_pronto_us {espera} < pulso_us {pulso} "
                    "(pronto antes de o reset terminar)")
    if pulso + espera > TOTAL_MAX:
        raise Falha(f"pulso+espera {pulso + espera}us > teto {TOTAL_MAX}us "
                    "(suspeita de unidade errada na extracao)")

    irq = seq["irq"]
    _chaves(irq, IRQ, "irq")
    trigger = irq["trigger"]
    if trigger not in IRQ_TRIGGERS:
        raise Falha(f"irq.trigger {trigger!r} fora de {IRQ_TRIGGERS}")
    wake_capable = _bool(irq["wake_capable"], "irq.wake_capable")
    _int(irq["debounce_us"], "irq.debounce_us", 0, DEBOUNCE_MAX)

    wakeup = seq["wakeup"]
    _chaves(wakeup, WAKEUP, "wakeup")
    habilitado = _bool(wakeup["habilitado"], "wakeup.habilitado")
    manter_vdd = _bool(wakeup["manter_vdd_suspend"],
                       "wakeup.manter_vdd_suspend")
    # Cruzamento IRQ x wakeup x suspend: as tres pecas contam a mesma
    # historia ou e FAIL (wake sem IRQ capaz = aparelho nao acorda;
    # wake sem vdd em suspend = sensor morto nao gera IRQ).
    if habilitado != wake_capable:
        raise Falha("wakeup.habilitado diverge de irq.wake_capable "
                    "(IRQ x wakeup inconsistentes)")
    if habilitado:
        if wakeup["fonte"] != "irq":
            raise Falha("wakeup habilitado exige fonte=irq nesta lane")
        if not manter_vdd:
            raise Falha("wakeup habilitado exige manter_vdd_suspend=true "
                        "(sensor sem vdd nao gera IRQ de wake)")
    else:
        if wakeup["fonte"] is not None:
            raise Falha("wakeup desabilitado exige fonte null")
        if manter_vdd:
            raise Falha("manter_vdd_suspend=true sem wakeup e dreno "
                        "sem funcao (fail-closed)")

    pinctrl = seq["pinctrl"]
    _chaves(pinctrl, PINCTRL, "pinctrl")
    if pinctrl["estado_default"] != "default" or pinctrl["estado_sleep"] != "sleep":
        raise Falha("pinctrl exige estado_default=default e estado_sleep=sleep")
    bias_esperado = BIAS_POR_TRIGGER[trigger]
    if pinctrl["irq_bias_default"] != bias_esperado:
        raise Falha(f"irq_bias_default {pinctrl['irq_bias_default']!r} incoerente "
                    f"com trigger {trigger!r} (esperado {bias_esperado!r})")
    # Em sleep, o bias so pode sumir se nada precisa acordar o SoC.
    bias_sleep_esperado = bias_esperado if habilitado else "none"
    if pinctrl["irq_bias_sleep"] != bias_sleep_esperado:
        raise Falha(f"irq_bias_sleep {pinctrl['irq_bias_sleep']!r} != "
                    f"{bias_sleep_esperado!r} (wake={'on' if habilitado else 'off'}: "
                    "bias de wake retido em sleep, sem wake bias none)")

    pm = seq["runtime_pm"]
    _chaves(pm, RUNTIME_PM, "runtime_pm")
    autosuspend = _bool(pm["autosuspend"], "runtime_pm.autosuspend")
    manter_irq = _bool(pm["manter_irq_ativo"], "runtime_pm.manter_irq_ativo")
    if autosuspend:
        _int(pm["atraso_ms"], "runtime_pm.atraso_ms", ATRASO_MIN, ATRASO_MAX)
        if habilitado and not manter_irq:
            raise Falha("autosuspend com wakeup exige manter_irq_ativo=true "
                        "(suspender matando a IRQ de wake)")
    else:
        if pm["atraso_ms"] is not None:
            raise Falha("autosuspend=false exige atraso_ms null")
        if not manter_irq:
            raise Falha("sem autosuspend, manter_irq_ativo tem de ser true "
                        "(sensor sempre ligado sem IRQ ativa e incoerente)")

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
        print("uso: check_fprint3.py <arquivo.json> [...]", file=sys.stderr)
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
