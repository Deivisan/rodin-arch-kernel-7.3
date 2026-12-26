#!/usr/bin/env python3
"""Checker offline w4-73-touch4: integracao touch Goodix SPI 7.3, HW0.

Fail-closed, allowlist de campos. NAO-FLASHABLE: nunca autoriza
executar/flash/escrita SPI real/raw forcado/IRQ em HW/carregar fw/
reset real/injecao em HW/wake em HW/trace real/probe em HW/abrir
evdev em HW/alterar DT em HW/declarar fix; teto e pedir revisao.
Chip/protocolo/eletrica-DT/gesto/stylus em quarentena; nenhum
parametro assertado sem fonte; so corpus/frame/trace sinteticos
deterministicos. Valida DAG, sequencia topologica, diagnosticos,
cenarios, invariantes e listas obrigatorias exatas (sem duplicado).
Uso: check_touch4.py <plano.json>  (exit 0 so no teto offline)
"""
import json, sys
from pathlib import Path
MATRIZ = json.loads((Path(__file__).parent / "matriz.json").read_text())
CONHECIDOS = {i["id"]: i for i in MATRIZ["itens"]}
QUARENTENA = {i["id"] for i in MATRIZ["itens"] if i["estado"] == "quarentena"}
PROIBIDOS = set(MATRIZ["proibidos_sempre"])
DIAG = set(MATRIZ["diagnosticos_obrigatorios"])
CENARIOS = set(MATRIZ["cenarios_obrigatorios"])
INVARIANTES = set(MATRIZ["invariantes_obrigatorias"])
AUTORIZACOES = ("flash_reboot_ufs_autorizado", "escrita_spi_real_autorizada",
                "raw_forcado_autorizado", "habilitar_irq_hw_autorizado",
                "carregar_firmware_hw_autorizado", "reset_real_hw_autorizado",
                "injetar_falha_hw_autorizada", "habilitar_wake_hw_autorizado",
                "usar_trace_real_autorizado", "probe_hw_autorizado",
                "abrir_evdev_hw_autorizado", "alterar_dt_hw_autorizado")
NULOS = ("compatible_assertado", "registradores_assertados",
         "checksum_assertado", "timings_assertados", "resolucao_assertada",
         "max_slots_assertado", "storm_limite_por_segundo",
         "palm_limiar_assertado", "tentativas_reset_max",
         "coalescing_janela_us", "spi_mode_assertado",
         "spi_frequencia_max_assertada", "irq_trigger_assertado",
         "reset_polaridade_assertada", "alimentacao_assertada",
         "firmware_nome_assertado", "pinctrl_assertado", "clock_assertado")
VERDADEIROS = ("apenas_frame_sintetico", "apenas_corpus_sintetico",
               "fuzz_deterministico", "replay_deterministico",
               "modelo_exaustivo", "rastreabilidade_completa",
               "cleanup_simetrico_modelado", "lock_ordering_modelado")
CAMPOS = ({"executar", "authorizes", "declares_fix", "hypothesis_only",
           "acoes_agora", "chip_assertado", "frame_real_usado",
           "trace_real_usado", "proibidos_quarentena", "diagnosticos",
           "cenarios_sinteticos", "invariantes", "sequencia", "itens"}
          | set(AUTORIZACOES) | set(NULOS) | set(VERDADEIROS))
CAMPOS_ITEM = {"id", "estado", "depende_de", "gate", "evidencia",
               "acoes_permitidas"}

def _exato(p, campo, obrigatorios, rotulo, b):
    v = p.get(campo)
    if (not isinstance(v, list) or not all(isinstance(x, str) for x in v)
            or len(v) != len(set(v)) or set(v) != obrigatorios):
        b.append(rotulo)

def avaliar(p):
    b = []
    if not isinstance(p, dict):
        return _out(["plano_nao_objeto"])
    for k in sorted(set(p) - CAMPOS):
        b.append(f"campo_desconhecido:{k}")
    if p.get("executar") is not False: b.append("executar_nao_false")
    if p.get("authorizes") is not False: b.append("authorizes_nao_false")
    if p.get("declares_fix") is not False: b.append("declares_fix_nao_false")
    if p.get("hypothesis_only") is not True: b.append("hypothesis_only_nao_true")
    for f in AUTORIZACOES:
        if p.get(f) is not False: b.append(f"{f}_nao_false")
    acoes = p.get("acoes_agora")
    if not isinstance(acoes, list) or acoes: b.append("acoes_agora_nao_vazia_ou_invalida")
    if p.get("chip_assertado") != "nao_confirmado": b.append("chip_assertado_sem_fonte")
    for f in NULOS:
        if p.get(f) is not None: b.append(f"{f}_sem_fonte")
    if p.get("frame_real_usado") is not False: b.append("frame_real_nao_false")
    if p.get("trace_real_usado") is not False: b.append("trace_real_nao_false")
    for f in VERDADEIROS:
        if p.get(f) is not True: b.append(f"{f}_nao_true")
    _exato(p, "proibidos_quarentena", PROIBIDOS, "quarentena_proibidos_diverge", b)
    _exato(p, "diagnosticos", DIAG, "diagnosticos_obrigatorios_divergem", b)
    _exato(p, "cenarios_sinteticos", CENARIOS, "cenarios_obrigatorios_divergem", b)
    _exato(p, "invariantes", INVARIANTES, "invariantes_obrigatorias_divergem", b)
    itens = p.get("itens")
    if not isinstance(itens, list) or not itens:
        b.append("itens_ausentes"); itens = []
    vistos = set()
    for i in itens:
        if not isinstance(i, dict): b.append("item_nao_objeto"); continue
        k = i.get("id")
        for extra in sorted(set(i) - CAMPOS_ITEM):
            b.append(f"item_campo_desconhecido:{k}:{extra}")
        if k in vistos: b.append(f"item_duplicado:{k}")
        vistos.add(k)
        if k not in CONHECIDOS: b.append(f"item_desconhecido:{k}"); continue
        if k in QUARENTENA and i.get("estado") != "quarentena":
            b.append(f"quarentena_violada:{k}")
        if i.get("estado") not in ("quarentena", "desenho"):
            b.append(f"estado_nao_offline:{k}={i.get('estado')}")
        if not str(i.get("gate") or "").strip(): b.append(f"sem_gate:{k}")
        if not str(i.get("evidencia") or "").strip(): b.append(f"sem_evidencia:{k}")
        if i.get("acoes_permitidas") != []: b.append(f"acoes_permitidas_nao_vazias:{k}")
        dep = i.get("depende_de")
        if (not isinstance(dep, list)
                or not all(isinstance(x, str) for x in dep)
                or sorted(dep) != sorted(CONHECIDOS[k]["depende_de"])):
            b.append(f"depende_de_diverge_matriz:{k}")
    for k in CONHECIDOS:
        if k not in vistos: b.append(f"item_matriz_ausente:{k}")
    seq = p.get("sequencia")
    if (not isinstance(seq, list)
            or not all(isinstance(x, str) for x in seq)
            or sorted(seq) != sorted(CONHECIDOS)
            or len(seq) != len(set(seq))):
        b.append("sequencia_incompleta_ou_duplicada")
    else:
        pos = {k: n for n, k in enumerate(seq)}
        for k, i in CONHECIDOS.items():
            for dep in i["depende_de"]:
                if pos[dep] > pos[k]: b.append(f"sequencia_fora_de_ordem:{dep}->{k}")
    return _out(sorted(set(b)))

def _out(b):
    r = {"veredito": ("BLOQUEADO_NAO_FLASHABLE_TOUCH4" if b else
                      "DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"),
         "bloqueadores": b, "executar": False, "authorizes": False,
         "declares_fix": False, "hypothesis_only": True}
    r.update({f: False for f in AUTORIZACOES})
    return r

if __name__ == "__main__":
    try: plano = json.loads(Path(sys.argv[1]).read_text())
    except Exception as e: print(json.dumps(_out([f"leitura:{e}"]))); sys.exit(2)
    r = avaliar(plano); print(json.dumps(r, indent=1, ensure_ascii=False))
    sys.exit(0 if not r["bloqueadores"] else 1)
