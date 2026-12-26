"""Politica TPM/fTPM via TEE (desenho) p/ rodin 7.3. NAO-FLASHABLE, HW=0.

Nada foi medido: nao se afirma TPM discreto, TA de fTPM presente, tipo
de TEE, interface nem valor de PCR algum (PCR null honesto). Enroll/
ownership e proibido nesta lane. So regras fail-closed recomputadas
sobre exemplos sinteticos rotulados.
"""
LANE = "w9-73-tpm9"
KERNEL = "7.3"
DEVICE = "rodin/MT6899"
VEREDITO_TETO = "bloqueado-tpm-ftpm-nao-medido-nao-flashable"
PLACAR = {"cumpridos": 54, "total": 190}

# Bancos PCR do desenho: sha1 rejeitado (fraco); digest_bytes e o tamanho
# que um valor/extend teria de ter -- nenhum valor real e afirmado.
BANCOS = {"sha1": 20, "sha256": 32, "sha384": 48}
BANCOS_ACEITOS = ("sha256", "sha384")
PCR_MIN, PCR_MAX = 0, 23
# Uso proposto por PCR (convencao PC/TCG como desenho, nao medicao rodin).
USO_PCR = {
    0: "firmware", 1: "config-firmware", 2: "option-rom",
    3: "config-option-rom", 4: "bootloader", 5: "tabela-particao",
    6: "transicao-estado", 7: "secure-boot", 8: "kernel-cmdline",
    9: "initramfs", 10: "ima", 11: "imagem-unificada",
    12: "credenciais-boot", 13: "sysext", 14: "mok-shim",
    15: "sistema", 16: "debug", 17: "drtm", 18: "drtm", 19: "drtm",
    20: "drtm", 21: "drtm", 22: "drtm", 23: "aplicacao",
}
# Leitura de desenho vs operacao proibida nesta lane (enroll incluso).
OPS_LEITURA = ("get-capability", "pcr-read")
OPS_PROIBIDAS = ("enroll", "take-ownership", "clear", "create-ak",
                 "quote", "seal", "unseal", "pcr-extend", "pcr-reset",
                 "nv-define", "nv-write", "dictionary-attack-reset")
OPS = OPS_LEITURA + OPS_PROIBIDAS

ENROLL = {"autorizado": False, "requer_ok_explicito": True,
          "estado_na_maquina": False}
PROIBIDOS = sorted([
    "clear", "dl0-playback", "enroll", "fastboot", "flash",
    "gpt-write", "nv-write", "pcr-extend-real", "pcr-reset",
    "promover-gate", "quote-com-ak", "reboot", "seal-unseal",
    "slot-switch", "take-ownership", "ufs-write",
])
# Afirmacoes que nunca aparecem fora de "proibidos" (pos-NFKD).
CONTRABANDO = ("tpm-ativo", "ftpm-ativo", "pcr-medido", "enroll-feito",
               "ownership-tomada", "quote-valida", "flash-autorizado")


def avaliar_pedido(op, pcr, banco, digest_hex):
    """Recomputa o veredito de desenho de um pedido sintetico.

    Leitura de desenho exige PCR null: qualquer digest/valor alegado
    rejeita. Enroll e demais escritas rejeitam sempre nesta lane,
    mesmo bem formadas. Retorna aceito/rejeitado-desenho:<motivo>.
    """
    import re
    if op not in OPS:
        return "rejeitado-desenho:operacao-desconhecida"
    if op in OPS_PROIBIDAS:
        return ("rejeitado-desenho:enroll-proibido" if op == "enroll"
                else "rejeitado-desenho:operacao-proibida")
    if digest_hex is not None:
        if not (isinstance(digest_hex, str)
                and re.fullmatch(r"[0-9a-f]+", digest_hex)
                and len(digest_hex) % 2 == 0):
            return "rejeitado-desenho:digest-malformado"
        return "rejeitado-desenho:pcr-valor-alegado"
    if op == "get-capability":
        if pcr is not None or banco is not None:
            return "rejeitado-desenho:capability-sem-pcr"
        return "aceito-desenho"
    # pcr-read
    if type(pcr) is not int or not PCR_MIN <= pcr <= PCR_MAX:
        return "rejeitado-desenho:pcr-fora-da-faixa"
    if banco not in BANCOS:
        return "rejeitado-desenho:banco-desconhecido"
    if banco not in BANCOS_ACEITOS:
        return "rejeitado-desenho:banco-fraco"
    return "aceito-desenho"
