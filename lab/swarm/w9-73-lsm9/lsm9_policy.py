"""Politica LSM (desenho) p/ Arch ARM rodin 7.3. NAO-FLASHABLE, HW=0.

Nada aqui foi medido no aparelho nem no kernel 7.3: compilado/ativo/modo/
politica sao null honestos na matriz. Este modulo so define as regras
fail-closed que o checker recomputa sobre exemplos sinteticos rotulados.
"""
LANE = "w9-73-lsm9"
KERNEL = "7.3"
DEVICE = "rodin/MT6899"
VEREDITO_TETO = "bloqueado-lsm-nao-medido-nao-flashable"
PLACAR = {"cumpridos": 54, "total": 190}

# LSMs reconhecidos pelo desenho. "major" = modulo de rotulagem/politica
# historicamente exclusivo: no maximo um na ordem de stacking proposta
# (selinux+apparmor juntos = rejeitado, nao "os dois enforcing").
MAJOR = ("selinux", "apparmor", "smack", "tomoyo")
MINOR = ("capability", "landlock", "lockdown", "yama", "integrity", "bpf")
CONHECIDOS = MAJOR + MINOR

# Ordem proposta (desenho, nao CONFIG_LSM medido): capability primeiro
# (semantica DAC/caps), lockdown cedo, major unico, bpf por ultimo.
ORDEM_PROPOSTA = ["capability", "landlock", "lockdown", "yama",
                  "integrity", "apparmor", "bpf"]
# Precedencias obrigatorias (a antes de b) validadas pelo checker.
PRECEDENCIAS = [("capability", "lockdown"), ("lockdown", "apparmor"),
                ("lockdown", "selinux"), ("integrity", "apparmor"),
                ("apparmor", "bpf"), ("selinux", "bpf")]

MODOS = ("permissive", "enforcing", "disabled")
# Gate permissive -> enforcing (desenho): so com politica provada.
GATE_ENFORCING = {
    "dias_permissive_min": 7,
    "exige_politica_sha256": True,
    "exige_carga_rc_zero": True,
    "exige_log_sem_negacao_critica": True,
    "transicao_autorizada": False,
    "aplicado": False,
    "medido": False,
}
PROIBIDOS = sorted([
    "alegar-politica-carregada-sem-prova", "dl0-playback",
    "enforcing-sem-gate", "fastboot", "flash", "gpt-write",
    "major-duplo-no-stacking", "permissive-como-enforcing",
    "promover-gate", "reboot", "slot-switch", "ufs-write",
])
# Afirmacoes que nunca podem aparecer fora de "proibidos" (pos-NFKD).
CONTRABANDO = ("enforcing-ativo", "politica-carregada", "selinux-ativo",
               "apparmor-ativo", "lsm-medido", "flash-autorizado")


def avaliar_stacking(ordem, modo, politica_sha256, carga_rc):
    """Recomputa o veredito de desenho de um exemplo sintetico.

    Retorna "aceito-desenho" ou "rejeitado-desenho:<motivo>". Enforcing
    sem politica com sha256 valido + rc==0 e rejeitado; permissive sem
    politica e aceito como desenho (nunca como prova de carga).
    """
    import re
    if not isinstance(ordem, list) or not ordem:
        return "rejeitado-desenho:ordem-vazia"
    if len(set(ordem)) != len(ordem):
        return "rejeitado-desenho:duplicado"
    if any(not isinstance(x, str) or x not in CONHECIDOS for x in ordem):
        return "rejeitado-desenho:desconhecido"
    if sum(1 for x in ordem if x in MAJOR) > 1:
        return "rejeitado-desenho:major-duplo"
    pos = {x: i for i, x in enumerate(ordem)}
    for a, b in PRECEDENCIAS:
        if a in pos and b in pos and pos[a] > pos[b]:
            return "rejeitado-desenho:precedencia"
    if modo not in MODOS:
        return "rejeitado-desenho:modo"
    if modo == "enforcing":
        if not (isinstance(politica_sha256, str)
                and re.fullmatch(r"[0-9a-f]{64}", politica_sha256)):
            return "rejeitado-desenho:enforcing-sem-politica"
        if type(carga_rc) is not int or carga_rc != 0:
            return "rejeitado-desenho:enforcing-carga-rc"
    return "aceito-desenho"
