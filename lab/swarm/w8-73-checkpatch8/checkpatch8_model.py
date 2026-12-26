#!/usr/bin/env python3
"""w8-73-checkpatch8: modelo dos 3 documentos da lane (baseline ausente,
politica de ratchet proposta e waivers). Fail-closed: enquanto a
baseline real nao for coletada com log na 7.3, contagens sao null,
politica nao esta vigente e nenhum waiver esta ativo."""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
FILES = {
    "baseline": "baseline-ausente.json",
    "politica": "politica-ratchet.json",
    "waivers": "waivers-expiracao.json",
}
SEVERIDADES = ["ERROR", "WARNING", "CHECK"]
FINGERPRINT_CAMPOS = ["tipo", "severidade", "path_relativo", "contexto_normalizado"]
FINGERPRINT_EXCLUIDOS = ["linha_absoluta"]
REGRAS = [
    "novo_achado_por_fingerprint_bloqueia_proposta",
    "melhoria_remocao_livre_sem_atualizar_baseline",
    "downgrade_severidade_nao_e_melhoria",
    "renomear_path_sem_alias_nao_reseta_fingerprint",
    "baseline_so_atualiza_com_log_e_revisao_independente",
    "ci_nunca_auto_atualiza_baseline",
    "waiver_expirado_achado_volta",
]
WAIVER_SCHEMA = [
    "id", "fingerprint", "path_exato", "severidade",
    "dono", "justificativa", "expira_em",
]


def load_bundle():
    return {k: json.loads((HERE / v).read_text()) for k, v in FILES.items()}


def _authorizes_falso(obj, caminho, erros):
    if isinstance(obj, dict):
        for chave, valor in obj.items():
            if chave == "authorizes" and valor is not False:
                erros.append(f"{caminho}.authorizes != false")
            _authorizes_falso(valor, f"{caminho}.{chave}", erros)
    elif isinstance(obj, list):
        for i, valor in enumerate(obj):
            _authorizes_falso(valor, f"{caminho}[{i}]", erros)


def check_bundle(bundle):
    e = []
    for nome, doc in bundle.items():
        _authorizes_falso(doc, nome, e)
        if doc.get("lane") != "w8-73-checkpatch8" or doc.get("kernel") != "7.3":
            e.append(f"{nome}: lane/kernel divergente")
        if doc.get("status") != "NAO-FLASHABLE":
            e.append(f"{nome}: sem rotulo NAO-FLASHABLE")
        if type(doc.get("hw")) is not int or doc.get("hw") != 0:
            e.append(f"{nome}: hw != 0 (int)")
        if doc.get("authorizes") is not False:
            e.append(f"{nome}: authorizes != false")
    base, pol, wav = bundle["baseline"], bundle["politica"], bundle["waivers"]
    # baseline: ausente de verdade, nada inventado
    if base.get("estado") != "ausente_nao_coletada":
        e.append("baseline: estado != ausente_nao_coletada")
    if base.get("contagens") != {s: None for s in SEVERIDADES}:
        e.append("baseline: contagens inventadas (devem ser null)")
    for campo in ("contagem_total", "commit_ref", "coletada_em", "log_ref"):
        if base.get(campo) is not None:
            e.append(f"baseline: {campo} inventado (deve ser null)")
    fp = base.get("fingerprint_schema") or {}
    if fp.get("campos") != FINGERPRINT_CAMPOS:
        e.append("baseline: fingerprint campos divergentes")
    if fp.get("excluidos") != FINGERPRINT_EXCLUIDOS:
        e.append("baseline: linha absoluta deve ficar fora do fingerprint")
    if fp.get("algoritmo") != "sha256" or fp.get("vigente") is not False:
        e.append("baseline: fingerprint nao pode estar vigente sem coleta")
    # politica: proposta, nao vigente, teto zero por severidade
    if pol.get("vigente") is not False:
        e.append("politica: vigente sem baseline coletada")
    if pol.get("regras") != REGRAS:
        e.append("politica: regras divergentes/incompletas")
    if pol.get("teto_delta_por_severidade") != {s: 0 for s in SEVERIDADES}:
        e.append("politica: teto delta proposto deve ser 0/0/0")
    if pol.get("auto_atualiza_baseline") is not False:
        e.append("politica: auto-update de baseline proibido")
    # waivers: nenhum ativo, schema completo, ERROR nao waivavel
    if wav.get("waivers_ativos") != []:
        e.append("waivers: ativo sem baseline/achado real")
    if wav.get("schema_obrigatorio") != WAIVER_SCHEMA:
        e.append("waivers: schema incompleto")
    if wav.get("error_waivavel") is not False:
        e.append("waivers: ERROR nao e waivavel na proposta")
    teto = wav.get("prazo_maximo_dias_proposto")
    if type(teto) is not int or not (1 <= teto <= 90):
        e.append("waivers: prazo maximo proposto fora de 1..90")
    if wav.get("glob_amplo_permitido") is not False:
        e.append("waivers: glob amplo proibido (path exato)")
    # cross: baseline ausente trava politica e waivers
    if base.get("estado") == "ausente_nao_coletada":
        if pol.get("vigente") is not False or wav.get("waivers_ativos"):
            e.append("cross: baseline ausente com politica/waiver ativo")
    return sorted(set(e))
