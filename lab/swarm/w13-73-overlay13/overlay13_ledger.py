"""overlay13_ledger — contabilidade do desenho null (w13).

O resumo nao e decorativo: e recalculado dos slots e tem de bater
exatamente. Resumo que mente (ex.: declara slot preenchido, ou conta
menos nulls do que ha) e FAIL — e assim que um valor inventado
entraria "so no resumo" sem aparecer num slot.
"""
from overlay13_slots import SLOTS

CHAVES_RESUMO = {"slots_total", "slots_nulos", "slots_preenchidos", "cobertura_motivos"}


def calcular_resumo(slots):
    nulos = sum(1 for s in slots if isinstance(s, dict) and s.get("valor") is None)
    com_motivo = sum(
        1 for s in slots
        if isinstance(s, dict) and isinstance(s.get("motivo"), str) and s["motivo"]
    )
    return {
        "slots_total": len(slots),
        "slots_nulos": nulos,
        "slots_preenchidos": len(slots) - nulos,
        "cobertura_motivos": com_motivo,
    }


def validar_resumo(resumo, slots):
    """Retorna lista de erros (vazia = ok). Fail-closed em tipo e valor."""
    erros = []
    if not isinstance(resumo, dict):
        return ["resumo: nao e objeto"]
    if set(resumo.keys()) != CHAVES_RESUMO:
        erros.append("resumo: chaves divergentes do schema")
        return erros
    for chave, valor in resumo.items():
        # bool e subclasse de int: True nao e contagem.
        if type(valor) is not int:
            erros.append(f"resumo.{chave}: nao e int (bool/float/str nao passa)")
    if erros:
        return erros
    esperado = calcular_resumo(slots)
    for chave in sorted(CHAVES_RESUMO):
        if resumo[chave] != esperado[chave]:
            erros.append(
                f"resumo.{chave}: {resumo[chave]} != recalculado {esperado[chave]}"
            )
    if esperado["slots_total"] != len(SLOTS):
        erros.append("resumo: total de slots diverge do registro canonico")
    if esperado["slots_preenchidos"] != 0:
        erros.append("resumo: desenho null honesto nao tem slot preenchido")
    return erros
