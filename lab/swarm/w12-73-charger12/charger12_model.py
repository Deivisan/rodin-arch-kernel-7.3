"""Modelo offline w12-73-charger12: IgnorePkg pendente travado (charger).

NAO-FLASHABLE, prova_hw=0, authorizes=false. Desenho apenas: nenhum
pacote real e afirmado, nenhum pacman.conf e escrito, nenhum upgrade
e autorizado. Ids abaixo sao categorias de desenho, nao nomes provados
de pacote no rodin/MT6899 7.3 -- inventariar o nome real e lacuna.
"""

LANE = "w12-73-charger12"
KERNEL = "7.3"
ROTULO = "NAO-FLASHABLE"
TETO = "IGNOREPKG_PENDENTE_TRAVADO_PEDIR_REVISAO_CARGA_PROIBIDA"
BLOQUEADO = "BLOQUEADO_CHARGER12_IGNOREPKG_TRAVADO_SEM_CARGA"

# ordem = ordem na linha IgnorePkg de desenho e ordem de revisao;
# nenhum item sai antes de todos os anteriores serem revisados, e
# nesta lane nenhum sai (remover_autorizado=false invariante).
ENTRADAS = {
    "kernel-rodin-design": {"ordem": 1, "risco": "critico"},
    "firmware-charger-design": {"ordem": 2, "risco": "critico"},
    "tcpc-pd-stack-design": {"ordem": 3, "risco": "alto"},
    "gauge-tools-design": {"ordem": 4, "risco": "alto"},
    "power-userspace-design": {"ordem": 5, "risco": "medio"},
}

DESBLOQUEIO_EXIGE = [
    "fonte-primaria-7.3",
    "revisao-independente",
    "ok-explicito-deivison",
]

PROIBIDOS_OBRIGATORIOS = {
    "carga", "remover-ignorepkg", "upgrade-pacote-charger",
    "editar-pacman-conf", "pd-request", "pps", "ilim-write",
    "ichg-write", "gauge-write", "fault-clear", "offmode",
    "flash", "reboot", "ufs-write",
}

CHAVES_PLANO = {
    "lane", "kernel", "rotulo", "prova_hw", "authorizes", "executar",
    "carga_autorizada", "flashable", "mecanismo", "ignorepkg_linha",
    "acoes_agora", "proibidos", "entradas",
}
CHAVES_ENTRADA = {
    "pacote", "ordem", "risco", "estado", "evidencia", "motivo",
    "lacuna", "desbloqueio_exige", "remover_autorizado",
    "upgrade_autorizado",
}


def linha_esperada():
    ids = sorted(ENTRADAS, key=lambda p: ENTRADAS[p]["ordem"])
    return "IgnorePkg = " + " ".join(ids)
