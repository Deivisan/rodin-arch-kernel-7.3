"""Checker fail-closed da lane w11-73-ledtrig11 (offline, sem I/O de HW).

rc 0=PASS_NO_GO, 1=FAIL, 2=erro (erro nunca vira PASS).
"""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ledtrig11_modelo import (LEDTRIG11_PRIORIDADE, LEDTRIG11_TRANSICOES,
                              ledtrig11_razao_ref)

LAB = Path(__file__).resolve().parent
ARQUIVOS = {"triggers": "ledtrig11_triggers.json",
            "arbitragem": "ledtrig11_arbitragem.json",
            "gates": "ledtrig11_gates.json"}
CABECALHO = {"lane": "w11-73-ledtrig11", "kernel": "7.3",
             "dispositivo": "rodin/MT6899", "rotulo": "NAO-FLASHABLE",
             "veredito": "NO_GO_LEDTRIG11_HW", "authorizes_load": False,
             "authorizes_flash": False, "authorizes_led_write": False,
             "authorizes_sysfs_write": False,
             "authorizes_trigger_write": False, "flashable": False,
             "prova_hw": 0}
TRIGGERS = set(LEDTRIG11_PRIORIDADE)
GATES = {"presenca-kconfig-trigger", "canal-led-73", "default-trigger-dt",
         "escrita-sysfs-trigger", "escala-brilho-ref66", "timer-limites",
         "pattern-tuplas", "heartbeat-semantica", "netdev-modo",
         "energia-charging-full", "torch-flash-exclusao",
         "backlight-fronteira-disp", "suspend-resume-restore",
         "panic-oops", "remocao-cleanup", "multicolor-canal"}


def _sem_duplicadas(pares):
    obj = {}
    for k, v in pares:
        if k in obj:
            raise ValueError(f"chave duplicada: {k}")
        obj[k] = v
    return obj


def ledtrig11_load_bundle():
    return {nome: json.loads((LAB / arq).read_text(),
                             object_pairs_hook=_sem_duplicadas)
            for nome, arq in ARQUIVOS.items()}


def ledtrig11_apply_mutation(bundle, mutacao):
    b = copy.deepcopy(bundle)
    alvo = b
    for passo in mutacao["path"][:-1]:
        alvo = alvo[passo]
    ultimo = mutacao["path"][-1]
    if mutacao.get("delete"):
        del alvo[ultimo]
    else:
        alvo[ultimo] = copy.deepcopy(mutacao["valor"])
    return b


def _cabecalho(doc, erros, nome, extras):
    if not isinstance(doc, dict):
        erros.append(f"{nome}: nao-objeto")
        return False
    if set(doc) != set(CABECALHO) | set(extras):
        erros.append(f"{nome}: chaves {sorted(set(doc) ^ (set(CABECALHO) | set(extras)))}")
    for k, v in CABECALHO.items():
        if k == "prova_hw":
            if doc.get(k) != 0 or isinstance(doc.get(k), bool) \
                    or not isinstance(doc.get(k), int):
                erros.append(f"{nome}.prova_hw != 0 int estrito")
        elif doc.get(k) is not v and doc.get(k) != v:
            erros.append(f"{nome}.{k} != {v!r}")
        elif isinstance(v, bool) and doc.get(k) is not v:
            erros.append(f"{nome}.{k} nao e bool false")
    return True


def ledtrig11_check(bundle):
    erros = []
    if not isinstance(bundle, dict) or set(bundle) != set(ARQUIVOS):
        return ["bundle: chaves exatas triggers/arbitragem/gates"]
    t, a, g = bundle["triggers"], bundle["arbitragem"], bundle["gates"]
    if not _cabecalho(t, erros, "triggers",
                      {"referencia_escala_66", "trigger_atual_73",
                       "default_trigger_73", "catalogo"}):
        return erros
    _cabecalho(a, erros, "arbitragem", {"prioridades", "estados",
                                        "transicoes", "regras"})
    _cabecalho(g, erros, "gates", {"gates"})

    ref = t.get("referencia_escala_66") or {}
    if set(ref) != {"brightness_66", "max_brightness_66", "razao",
                    "prova_73", "brightness_73", "max_brightness_73", "uso"}:
        erros.append("referencia_escala_66: chaves")
    if (ref.get("brightness_66"), ref.get("max_brightness_66")) != (6000, 16383):
        erros.append("referencia 6.6 nao e 6000/16383")
    elif ref.get("razao") != ledtrig11_razao_ref(6000, 16383):
        erros.append("razao referencia adulterada")
    if ref.get("prova_73") is not False or ref.get("brightness_73") is not None \
            or ref.get("max_brightness_73") is not None \
            or ref.get("uso") != "somente_referencia_66_nao_importar_73":
        erros.append("referencia 6.6 importada como prova 7.3")
    if t.get("trigger_atual_73") is not None \
            or t.get("default_trigger_73") is not None:
        erros.append("trigger atual/default 7.3 inventado")

    cat = t.get("catalogo") or []
    nomes = [c.get("nome") for c in cat if isinstance(c, dict)]
    if len(cat) != len(TRIGGERS) or set(nomes) != TRIGGERS \
            or len(set(nomes)) != len(nomes):
        erros.append("catalogo: conjunto exato de triggers")
    for c in cat:
        if not isinstance(c, dict) or set(c) != {
                "nome", "classe", "fonte_evento", "presenca_73", "canal_73",
                "ativa_73", "default_73", "pode_dirigir_torch_flash",
                "risco", "gate"}:
            erros.append(f"catalogo item chaves: {c!r:.80}")
            continue
        if c["presenca_73"] != "nao_provada" or c["canal_73"] != "desconhecido" \
                or c["ativa_73"] is not False or c["default_73"] is not False \
                or c["pode_dirigir_torch_flash"] is not False:
            erros.append(f"trigger {c['nome']}: presenca/canal/ativa/torch")
        if c["gate"] not in GATES or not c["classe"] or not c["risco"]:
            erros.append(f"trigger {c['nome']}: gate/classe/risco")

    prio = a.get("prioridades") or []
    pares = [(p.get("nome"), p.get("prioridade")) for p in prio
             if isinstance(p, dict)]
    if dict(pares) != LEDTRIG11_PRIORIDADE or len(prio) != len(TRIGGERS):
        erros.append("prioridades: mapa exato do desenho")
    for p in prio:
        if not isinstance(p, dict) or set(p) != {"nome", "prioridade",
                                                 "exclusivo_com",
                                                 "provado_73"} \
                or p["provado_73"] is not False \
                or not isinstance(p["exclusivo_com"], list) \
                or any(x not in TRIGGERS for x in p["exclusivo_com"]):
            erros.append(f"prioridade item: {p!r:.80}")
    if a.get("estados") != list(LEDTRIG11_TRANSICOES):
        erros.append("estados: lista exata")
    esperado_trans = sorted([de, para] for de, paras
                            in LEDTRIG11_TRANSICOES.items() for para in paras)
    if sorted(a.get("transicoes") or []) != esperado_trans:
        erros.append("transicoes: conjunto exato (removed e terminal)")
    regras = a.get("regras") or {}
    if regras != {"um_trigger_por_led": True,
                  "troca_limpa_estado_anterior": "desenho_nao_provado_73",
                  "brightness_apos_troca_73": None,
                  "suspend_restaura_73": "desconhecido",
                  "torch_flash_fora_do_desenho": True,
                  "backlight_dono": "fronteira_disp_desconhecido_73"}:
        erros.append("regras arbitragem adulteradas")

    gates = g.get("gates") or []
    ids = [x.get("id") for x in gates if isinstance(x, dict)]
    if len(gates) != len(GATES) or set(ids) != GATES \
            or len(set(ids)) != len(ids):
        erros.append("gates: conjunto exato")
    for x in gates:
        if not isinstance(x, dict) or set(x) != {"id", "estado", "evidencia",
                                                 "fecha_gate", "detalhe"} \
                or x["estado"] != "nao_provado_73" \
                or x["evidencia"] != "ausente" \
                or x["fecha_gate"] is not False or not x["detalhe"]:
            erros.append(f"gate item: {x!r:.80}")
    return erros


def main(argv):
    try:
        bundle = ledtrig11_load_bundle()
        if argv == []:
            pass
        elif len(argv) == 2 and argv[0] == "--fixture":
            doc = json.loads((LAB / argv[1]).read_text(),
                             object_pairs_hook=_sem_duplicadas)
            bundle = ledtrig11_apply_mutation(bundle, doc["mutacao"])
        else:
            print("ERRO uso: ledtrig11_check.py [--fixture fixtures/X.json]")
            return 2
    except Exception as exc:  # erro nunca vira PASS
        print(f"ERRO {exc}")
        return 2
    erros = ledtrig11_check(bundle)
    if erros:
        print("FAIL " + "; ".join(erros) + " authorizes=false")
        return 1
    print("PASS_NO_GO NO_GO_LEDTRIG11_HW NAO-FLASHABLE prova_hw=0 "
          "authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
