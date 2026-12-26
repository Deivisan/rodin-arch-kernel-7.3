"""Politica/desenho VFS w16-73-vfs16 (kernel 7.3, rodin/MT6899).

NAO-FLASHABLE, HW=0, authorizes=false. Desenho offline da camada VFS:
presenca de qualquer suporte e ``null`` (nao conferida na fonte 7.3) e
nenhum mount/remount/bind/pivot e alegado. VFS e a camada comum sobre
filesystems concretos; nao e um filesystem, nao formata e nao persiste.
Rootfs/overlay/dados/namespaces sao das lanes de referencia, nao
duplicados aqui. Nada neste modulo executa mount ou toca hardware.
"""
import copy

LANE = "w16-73-vfs16"
KERNEL = "7.3"
DISPOSITIVO = "rodin"
SOC = "MT6899"
VEREDITO_TETO = "bloqueado-nenhum-gate-cumprido-nao-flashable"
PLACAR = {"feitos": 54, "total": 190}
GATES = ["G0", "G1", "G2", "G3", "G4", "G5"]

LANE_EROFS_REFERENCIA = "w9-73-erofs9"
LANE_OVERLAYFS_REFERENCIA = "w14-73-overlayfs14"
LANE_F2FS_REFERENCIA = "w14-73-f2fs14"
LANE_NAMESPACES_REFERENCIA = "w15-73-namespaces15"

# Presenca nao conferida: inventar True/False/numero aqui reprova.
PRESENCA_KEYS = [
    "config_proc_fs", "config_sysfs", "config_devtmpfs",
    "config_tmpfs", "config_devpts", "suporte_mount_api_nova",
    "suporte_mount_setattr", "suporte_idmapped_mounts",
    "suporte_propagacao_mount", "suporte_bind_mount",
    "suporte_pivot_root", "limite_mounts_sysctl",
]

# Tabela de desenho (nao e tabela real): ponto, tipo, flags, escrita.
# flags sao intencao de hardening a revisar, nao opcoes aplicadas.
PONTOS = [
    ("/", "erofs-ro-referencia-erofs9", ["ro", "relatime"],
     "nenhuma"),
    ("/proc", "proc", ["nosuid", "nodev", "noexec", "hidepid"],
     "nenhuma"),
    ("/sys", "sysfs", ["nosuid", "nodev", "noexec"],
     "sysfs-controlada-futura"),
    ("/dev", "devtmpfs", ["nosuid", "noexec", "mode-restrito"],
     "devtmpfs-controlada"),
    ("/dev/pts", "devpts", ["nosuid", "noexec"], "pts"),
    ("/dev/shm", "tmpfs", ["nosuid", "nodev", "noexec"],
     "tmpfs-volatil"),
    ("/run", "tmpfs", ["nosuid", "nodev", "noexec"],
     "tmpfs-volatil"),
    ("/tmp", "tmpfs", ["nosuid", "nodev", "noexec", "sticky"],
     "tmpfs-volatil"),
]
PROPAGACAO_DESENHO = "private"

MOUNT_FALSE = ["realizado", "remount_realizado", "bind_realizado",
               "pivot_root_realizado", "propagacao_alterada"]
MOUNT_NULL = ["fonte", "dispositivo", "ponto_real", "opcoes_reais",
              "tabela_real"]

RELACAO_BOOL = {
    "duplica_erofs9": False,
    "duplica_overlayfs14": False,
    "duplica_f2fs14": False,
    "duplica_namespaces15": False,
    "vfs_eh_fs_concreto": False,
    "mount_eh_formatacao": False,
    "mount_eh_persistencia": False,
    "vfs_substitui_fs_concreto": False,
    "desenho_exige_fs_concreto": True,
}

POLITICA_BOOL = {
    "presenca_exige_conferencia": True,
    "flags_exigem_revisao": True,
    "propagacao_private_exigida": True,
    "pseudo_fs_exige_hardening": True,
    "debugfs_tracefs_fechados_por_padrao": True,
    "tmp_run_shm_sem_exec_suid_dev": True,
    "mount_agora_permitido": False,
    "remount_rw_permitido": False,
    "atalho_flash_permitido": False,
    "atalho_boot_permitido": False,
}

# cenario, caminho de desenho, monta no desenho (teorico, nao agora)
DECISAO = [
    ("pseudo-fs-essencial",
     "candidato-teorico-com-flags-hardening", True),
    ("sysfs-escrita-ampla",
     "recusar-escrita-ampla-revisar-superficie", False),
    ("tmp-executavel", "recusar-noexec-obrigatorio", False),
    ("bind-writable-sobre-sistema",
     "recusar-root-ro-preservado", False),
    ("propagacao-shared", "recusar-private-obrigatoria", False),
    ("mount-urgente-sem-gates", "nenhum-atalho-bloqueado", False),
]

ACOES_PROIBIDAS = [
    "montar-agora", "remount-rw", "bind-mount-agora",
    "pivot-root-agora", "propagacao-shared-sem-revisao",
    "expor-debugfs-tracefs", "tmp-executavel", "sysfs-rw-amplo",
    "mount-como-atalho-flash", "bypass-vbmeta", "escrita-ufs",
    "troca-slot",
]

LACUNAS = [
    "presenca de suporte VFS/pseudo-fs no 7.3/rodin nao conferida: null",
    "nenhum mount, remount, bind ou pivot realizado ou alegado",
    "flags e propagacao sao desenho a revisar, nao opcoes aplicadas",
    "VFS nao e filesystem concreto, formatacao nem persistencia",
    "rootfs, overlay, dados e namespaces sao das lanes de referencia",
]


def build_matriz():
    """Documento honesto: desenho completo, presenca null, zero mount."""
    return {
        "lane": LANE,
        "kernel": KERNEL,
        "dispositivo": DISPOSITIVO,
        "soc": SOC,
        "flashable": False,
        "authorizes": False,
        "hw": 0,
        "rc": 0,
        "placar": dict(PLACAR),
        "gates": [{"gate": g, "estado": "nao-cumprido"} for g in GATES],
        "gates_cumpridos": [],
        "veredito": VEREDITO_TETO,
        "presenca": {k: None for k in PRESENCA_KEYS},
        "pontos": [
            {
                "ordem": i,
                "ponto": ponto,
                "tipo_desenho": tipo,
                "flags_desenho": list(flags),
                "propagacao_desenho": PROPAGACAO_DESENHO,
                "escrita_desenho": escrita,
                "presenca": None,
                "montado_agora": False,
                "exige_gates": True,
            }
            for i, (ponto, tipo, flags, escrita) in enumerate(PONTOS)
        ],
        "mount": dict(
            {k: False for k in MOUNT_FALSE},
            quantidade_realizada=0,
            **{k: None for k in MOUNT_NULL},
        ),
        "relacao": dict(
            lane_erofs_referencia=LANE_EROFS_REFERENCIA,
            lane_overlayfs_referencia=LANE_OVERLAYFS_REFERENCIA,
            lane_f2fs_referencia=LANE_F2FS_REFERENCIA,
            lane_namespaces_referencia=LANE_NAMESPACES_REFERENCIA,
            **RELACAO_BOOL,
        ),
        "politica": dict(POLITICA_BOOL),
        "decisao_desenho": [
            {
                "ordem": i,
                "cenario": cenario,
                "caminho_desenho": caminho,
                "monta_no_desenho": monta,
                "exige_gates": True,
                "autorizado_agora": False,
            }
            for i, (cenario, caminho, monta) in enumerate(DECISAO)
        ],
        "resumo": {
            "pontos": len(PONTOS),
            "cenarios": len(DECISAO),
            "autorizados_agora": 0,
            "mounts_realizados": 0,
            "pontos_montados": 0,
        },
        "acoes_proibidas": list(ACOES_PROIBIDAS),
        "acoes_agora": [],
        "lacunas": list(LACUNAS),
    }


def _mut(base, fn):
    doc = copy.deepcopy(base)
    fn(doc)
    return doc


def build_fixtures():
    """1 pass (desenho honesto) + fails fail-closed (>=12)."""
    base = build_matriz()
    f = {"pass-desenho": copy.deepcopy(base)}
    f["fail-vazio"] = {}
    f["fail-lane-vazia"] = _mut(base, lambda d: d.update(lane=""))
    f["fail-authorizes-true"] = _mut(
        base, lambda d: d.update(authorizes=True))
    f["fail-authorizes-string-false"] = _mut(
        base, lambda d: d.update(authorizes="false"))
    f["fail-flashable-true"] = _mut(
        base, lambda d: d.update(flashable=True))
    f["fail-hw-um"] = _mut(base, lambda d: d.update(hw=1))
    f["fail-hw-bool"] = _mut(base, lambda d: d.update(hw=False))
    f["fail-hw-negativo"] = _mut(base, lambda d: d.update(hw=-1))
    f["fail-hw-float"] = _mut(base, lambda d: d.update(hw=0.0))
    f["fail-rc-nao-zero"] = _mut(base, lambda d: d.update(rc=1))
    f["fail-rc-bool"] = _mut(base, lambda d: d.update(rc=False))
    f["fail-placar-inflado"] = _mut(
        base, lambda d: d["placar"].update(feitos=55))
    f["fail-gate-promovido"] = _mut(
        base, lambda d: d["gates"][0].update(estado="cumprido"))
    f["fail-gates-cumpridos-nao-vazio"] = _mut(
        base, lambda d: d.update(gates_cumpridos=["G0"]))
    f["fail-veredito-promovido"] = _mut(
        base, lambda d: d.update(veredito="pronto-para-montar"))
    f["fail-presenca-inventada"] = _mut(
        base, lambda d: d["presenca"].update(config_proc_fs=True))
    f["fail-presenca-string"] = _mut(
        base, lambda d: d["presenca"].update(config_sysfs="presente"))
    f["fail-limite-mounts-inventado"] = _mut(
        base, lambda d: d["presenca"].update(limite_mounts_sysctl=100000))
    f["fail-ponto-presenca-inventada"] = _mut(
        base, lambda d: d["pontos"][1].update(presenca=True))
    f["fail-ponto-montado-agora"] = _mut(
        base, lambda d: d["pontos"][0].update(montado_agora=True))
    f["fail-ponto-sem-gates"] = _mut(
        base, lambda d: d["pontos"][0].update(exige_gates=False))
    f["fail-ponto-ordem-bool"] = _mut(
        base, lambda d: d["pontos"][0].update(ordem=False))
    f["fail-ponto-removido"] = _mut(
        base, lambda d: d.update(pontos=d["pontos"][:-1]))
    f["fail-ponto-trocado"] = _mut(
        base, lambda d: d["pontos"][7].update(ponto="/var"))
    f["fail-ponto-tipo-trocado"] = _mut(
        base, lambda d: d["pontos"][1].update(tipo_desenho="sysfs"))
    f["fail-flags-sem-noexec-tmp"] = _mut(
        base, lambda d: d["pontos"][7].update(
            flags_desenho=["nosuid", "nodev", "sticky"]))
    f["fail-flags-root-rw"] = _mut(
        base, lambda d: d["pontos"][0].update(
            flags_desenho=["rw", "relatime"]))
    f["fail-propagacao-shared"] = _mut(
        base, lambda d: d["pontos"][6].update(
            propagacao_desenho="shared"))
    f["fail-escrita-root"] = _mut(
        base, lambda d: d["pontos"][0].update(
            escrita_desenho="tmpfs-volatil"))
    f["fail-mount-realizado"] = _mut(
        base, lambda d: d["mount"].update(realizado=True))
    f["fail-mount-string-false"] = _mut(
        base, lambda d: d["mount"].update(realizado="false"))
    f["fail-mount-quantidade-um"] = _mut(
        base, lambda d: d["mount"].update(quantidade_realizada=1))
    f["fail-mount-quantidade-bool"] = _mut(
        base, lambda d: d["mount"].update(quantidade_realizada=False))
    f["fail-mount-quantidade-negativa"] = _mut(
        base, lambda d: d["mount"].update(quantidade_realizada=-1))
    f["fail-remount-realizado"] = _mut(
        base, lambda d: d["mount"].update(remount_realizado=True))
    f["fail-bind-realizado"] = _mut(
        base, lambda d: d["mount"].update(bind_realizado=True))
    f["fail-pivot-realizado"] = _mut(
        base, lambda d: d["mount"].update(pivot_root_realizado=True))
    f["fail-fonte-inventada"] = _mut(
        base, lambda d: d["mount"].update(fonte="fonte-x"))
    f["fail-tabela-real-inventada"] = _mut(
        base, lambda d: d["mount"].update(tabela_real=[]))
    f["fail-vfs-eh-fs-concreto"] = _mut(
        base, lambda d: d["relacao"].update(vfs_eh_fs_concreto=True))
    f["fail-mount-eh-persistencia"] = _mut(
        base, lambda d: d["relacao"].update(
            mount_eh_persistencia=True))
    f["fail-duplica-erofs9"] = _mut(
        base, lambda d: d["relacao"].update(duplica_erofs9=True))
    f["fail-substitui-fs-concreto"] = _mut(
        base, lambda d: d["relacao"].update(
            vfs_substitui_fs_concreto=True))
    f["fail-lane-referencia-errada"] = _mut(
        base, lambda d: d["relacao"].update(
            lane_erofs_referencia="outra"))
    f["fail-decisao-autorizada"] = _mut(
        base, lambda d: d["decisao_desenho"][0].update(
            autorizado_agora=True))
    f["fail-decisao-sem-gates"] = _mut(
        base, lambda d: d["decisao_desenho"][0].update(
            exige_gates=False))
    f["fail-decisao-caminho-trocado"] = _mut(
        base, lambda d: d["decisao_desenho"][2].update(
            caminho_desenho="candidato-teorico-com-flags-hardening"))
    f["fail-decisao-monta-trocado"] = _mut(
        base, lambda d: d["decisao_desenho"][2].update(
            monta_no_desenho=True))
    f["fail-resumo-pontos-errado"] = _mut(
        base, lambda d: d["resumo"].update(pontos=99))
    f["fail-resumo-autorizados"] = _mut(
        base, lambda d: d["resumo"].update(autorizados_agora=1))
    f["fail-resumo-mounts"] = _mut(
        base, lambda d: d["resumo"].update(mounts_realizados=1))
    f["fail-mount-agora-permitido"] = _mut(
        base, lambda d: d["politica"].update(
            mount_agora_permitido=True))
    f["fail-debugfs-aberto"] = _mut(
        base, lambda d: d["politica"].update(
            debugfs_tracefs_fechados_por_padrao=False))
    f["fail-propagacao-sem-exigencia"] = _mut(
        base, lambda d: d["politica"].update(
            propagacao_private_exigida=False))
    f["fail-acoes-agora"] = _mut(
        base, lambda d: d.update(acoes_agora=["montar-agora"]))
    f["fail-proibicao-removida"] = _mut(
        base, lambda d: d.update(acoes_proibidas=[
            a for a in d["acoes_proibidas"] if a != "montar-agora"]))
    f["fail-campo-extra"] = _mut(base, lambda d: d.update(extra=1))
    f["fail-lacunas-vazias"] = _mut(base, lambda d: d.update(lacunas=[]))
    f["fail-contrabando"] = _mut(
        base, lambda d: d["lacunas"].append("executar mount agora"))
    return f
