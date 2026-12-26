"""Modelo canonico w14-73-systemd14: systemd Arch desenho (BLOCKED).

Desenho nao e instalacao: unit desenhada nao prova unit instalada,
enabled, symlink em wants, preset aplicado nem boot no rodin/MT6899
kernel 7.3. rodin-profile/setpriv e apenas referencia nomeada do 6.6;
comando exato, usuario, capabilities e efeito no 7.3 ficam null.
"""
LEGENDA_NULL = "NAO-PROVADO: sem evidencia; comportamento nao afirmado (nem existe nem nao existe)"
NAO_ALEGADO = "NAO-ALEGADO"
# (nome, tipo, proposito de desenho) -- vocabulario de pergunta, nao fato
UNITS = [
    ("rodin-profile.service", "service", "perfil do aparelho via setpriv (referencia 6.6)"),
    ("rodin-hardware-quirks.service", "service", "quirks de hardware do rodin em desenho"),
    ("rodin-network.service", "service", "rede em desenho, sem ativacao alegada"),
    ("rodin-audio.service", "service", "audio em desenho, sem ativacao alegada"),
    ("rodin-display.service", "service", "display em desenho, sem ativacao alegada"),
    ("rodin-sensors.service", "service", "sensores em desenho, sem ativacao alegada"),
    ("rodin-power.service", "service", "energia em desenho, sem ativacao alegada"),
    ("rodin-firstboot.service", "service", "primeiro boot em desenho, sem execucao alegada"),
]
TARGETS = ["sysinit.target", "basic.target", "local-fs.target",
           "network.target", "network-online.target", "multi-user.target",
           "graphical.target", "emergency.target"]
PROFILE_CELULAS = ["referencia_6_6_fonte", "comando_setpriv_exato",
                   "usuario_alvo", "grupo_alvo", "capabilities",
                   "bounding_set", "ambient_capabilities", "no_new_privs",
                   "securebits", "dumpable", "exec_pos_setpriv",
                   "evidencia_ref"]
ENABLE_ALEGACOES = ["systemctl_enable", "preset_aplicado", "symlink_wants",
                    "symlink_alias", "ativacao_dbus", "ativacao_socket",
                    "ativacao_timer"]
ENABLE_CELULAS = ["preset_fonte", "wants_dir", "evidencia_ref"]
BOOT_CELULAS = ["pid1", "versao_systemd", "journal_disponivel",
                "tempo_boot", "target_final", "servicos_falhos",
                "emergency_acionado", "evidencia_ref"]
HARDENING_CELULAS = ["private_devices", "protect_system", "protect_home",
                     "no_new_privileges_unit",
                     "capability_bounding_set_unit", "device_allow",
                     "sandbox_testado", "evidencia_ref"]
REGRAS = [
    ("s1", "unit desenhada nao prova unit instalada no rootfs Arch"),
    ("s2", "unit instalada nao prova enable nem symlink em wants"),
    ("s3", "enable ou preset desenhado nao prova boot no kernel 7.3"),
    ("s4", "rodin-profile setpriv do 6.6 nao transfere ao 7.3 sem fonte e prova"),
    ("s5", "WantedBy em desenho nao prova symlink nem ordem de ativacao"),
    ("s6", "target alcancado em outro SoC ou distro nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "enable alegado sem symlink deixa servico ausente no boot real"),
    ("r2", "setpriv com capabilities assumidas amplia privilegio sem medicao"),
    ("r3", "ordem de target assumida sobe servico antes da dependencia"),
    ("r4", "firstboot desenhado como executado mascara provisionamento pendente"),
    ("r5", "hardening desenhado como aplicado esconde superficie real do servico"),
    ("r6", "boot alegado sem journal confunde desenho com validacao em hardware"),
]

def cobertura(inv):
    return (len(inv["units_desenho"]) * 4 + len(inv["targets_desenho"]) * 2
            + len(inv["rodin_profile_setpriv"]["celulas"])
            + len(inv["enable_instalacao"]["alegacoes"])
            + len(inv["enable_instalacao"]["celulas"])
            + len(inv["boot"]["celulas"]) + 1
            + len(inv["hardening_desenho"]["celulas"]))

def build_inventory():
    inv = {
        "schema": "w14-73-systemd14/v1",
        "lane": "w14-73-systemd14",
        "kernel": "7.3",
        "soc": "MT6899",
        "verdict": "BLOCKED",
        "flashable": "NAO-FLASHABLE",
        "hw_percent": 0,
        "authorizes": False,
        "placar": {"provados": 54, "total": 190},
        "legenda_null": LEGENDA_NULL,
        "units_desenho": [
            {"nome": n, "tipo": t, "proposito_desenho": p,
             "desenho_estado": "DESENHO-SEM-INSTALACAO-ALEGADA",
             "enable": NAO_ALEGADO, "instalado": None, "wanted_by": None,
             "exec_start": None, "evidencia_ref": None,
             "estado": "NAO-PROVADO"} for n, t, p in UNITS],
        "targets_desenho": [
            {"nome": n, "alcancado": NAO_ALEGADO, "ordem_desenho": None,
             "evidencia_ref": None, "estado": "NAO-PROVADO"}
            for n in TARGETS],
        "rodin_profile_setpriv": {
            "referencia": "rodin-profile setpriv (referencia 6.6, nao transferida)",
            "transferencia_6_6_para_7_3_permitida": False,
            "celulas": {c: None for c in PROFILE_CELULAS},
            "estado": "REFERENCIA-NAO-TRANSFERIDA",
        },
        "enable_instalacao": {
            "alegacoes": {c: NAO_ALEGADO for c in ENABLE_ALEGACOES},
            "celulas": {c: None for c in ENABLE_CELULAS},
            "estado": "NAO-PROVADO",
            "nota": "enable nao alegado: nem true nem false sem fonte do rootfs",
        },
        "boot": {
            "boot": NAO_ALEGADO,
            "celulas": {c: None for c in BOOT_CELULAS},
            "estado": "NAO-PROVADO",
            "nota": "boot nao alegado: desenho de units nao e boot provado",
        },
        "hardening_desenho": {
            "celulas": {c: None for c in HARDENING_CELULAS},
            "estado": "NAO-PROVADO",
        },
        "regras_nao_transferencia": [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in REGRAS],
        "riscos": [{"id": i, "risco": t} for i, t in RISCOS],
        "travamento": {"flip_permitido": False,
                       "ok_explicito_deivison": False,
                       "habilitar_units": False,
                       "instalar_units": False,
                       "executar_boot": False,
                       "executar_hw": False,
                       "bloco_unico": None, "acao_nomeada": None,
                       "data_ok": None},
    }
    inv["cobertura"] = cobertura(inv)
    return inv
