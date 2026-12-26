"""Rotas null ASoC (desenho offline): null = ausencia declarada, nunca
sucesso audivel, nunca fallback DL0/DL1/FS19xx. HW=0, authorizes=False."""
QUARENTENA = {"dl0", "dl1", "fs19xx", "playback0", "playback1", "spk-i2s"}
CAMPOS = {"origem", "destino", "dummy_declarado", "reivindica_sucesso",
          "reivindica_audivel", "fallback"}

def avaliar_rota_null(rota):
    """Retorna (veredito, bloqueadores). Teto nunca autoriza execucao."""
    b = []
    if not isinstance(rota, dict) or set(rota) != CAMPOS:
        return "BLOQUEADO_ROTA_NULL", ["chaves-rota"]
    for k in ("origem", "destino", "fallback"):
        v = rota.get(k)
        if v is not None and not isinstance(v, str):
            b.append(f"tipo-{k}")
        elif isinstance(v, str) and v.strip().lower() in QUARENTENA:
            b.append(f"quarentena-{k}:{v.strip().lower()}")
    if rota.get("destino") is not None:
        b.append("destino-nao-null")
    if rota.get("dummy_declarado") is not True:
        b.append("dummy-nao-declarado")
    if rota.get("reivindica_sucesso") is not False:
        b.append("sucesso-fingido")
    if rota.get("reivindica_audivel") is not False:
        b.append("audivel-fingido")
    if rota.get("fallback") is not None:
        b.append("fallback-presente")
    if not isinstance(rota.get("origem"), str) or not rota["origem"].strip():
        b.append("origem-vazia")
    b = sorted(set(b))
    if b:
        return "BLOQUEADO_ROTA_NULL", b
    return "ROTA_NULL_DECLARADA_SEM_HARDWARE_PEDIR_REVISAO", []
