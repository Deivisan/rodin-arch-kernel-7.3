"""Modelo w14-73-modules14 (kernel 7.3, rodin/MT6899, HW=0, NAO-FLASHABLE).

Eixo: desenho de modulos. ``MODULE_SIG`` segue ``null`` herdado do ledger
da w13-73-defconfig13 (aguardando-lane-dona/seguranca/prova-lane-dona,
bloqueia promocao): null nao e ``y``, nao e ``n``/not-set, nao e ausencia.
Esta lane e a dona que desenha o entorno, mas NAO resolve o null: sem
Kconfig 7.3 real, sem chave, sem build, decidir assinatura aqui seria
inventar. Vermagic e taint sao desenhados como nao-medidos/nao-observados,
nenhum modulo e carregado nem alegado, e a ausencia de ``ccci_ccif`` no
6.6 entra so como referencia que nao transfere prova para o 7.3.
authorizes=false e invariante; teto e pedir revisao.
"""

LANE = "w14-73-modules14"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "MT6899"
TETO = "MODULOS_DESENHO_PROPOSTO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEADO = "BLOQUEADO_MODULES14_7_3"
PROIBIDOS = ["fastboot", "flash", "force-push", "merge-main",
             "module-load", "reboot", "ufs-write"]

# simbolo -> (motivo, dono, gate, bloqueia_promocao). MODULE_SIG identico
# ao ledger defconfig13; os demais dependem dele (force/all/hash so fazem
# sentido com assinatura decidida) ou do vermagic (MODVERSIONS muda a
# string e a checagem de CRC de simbolos). Todos valor None, sempre.
NULOS = {
    "MODULE_SIG": ("aguardando-lane-dona", "seguranca",
                   "prova-lane-dona", True),
    "MODULE_SIG_ALL": ("depende-module-sig", "seguranca",
                       "prova-lane-dona", False),
    "MODULE_SIG_FORCE": ("depende-module-sig", "seguranca",
                         "decisao-deivison", True),
    "MODULE_SIG_HASH": ("depende-module-sig", "seguranca",
                        "conferir-kconfig-7.3", False),
    "MODVERSIONS": ("aguardando-kconfig-7.3", "kernel-7.3",
                    "conferir-kconfig-7.3", False),
}
MOTIVOS = ("aguardando-kconfig-7.3", "aguardando-lane-dona",
           "depende-module-sig")
DONOS = ("kernel-7.3", "seguranca")
GATES = ("conferir-kconfig-7.3", "decisao-deivison", "prova-lane-dona")

# Componentes classicos do vermagic (release + flags de config + arch).
# Desenho apenas: nenhum valor e alegado, pois nao ha .ko, nao ha build e
# nao ha kernel rodando nesta lane. Preencher qualquer um e FAIL.
VERMAGIC_COMPONENTES = ("arch", "mod_unload", "modversions", "preempt",
                        "release", "smp")

# Consequencias de desenho do taint (flags do kernel), como hipotese:
# carregar modulo sem assinatura marca 'E', out-of-tree marca 'O', carga
# forcada marca 'F'. Nada disso foi observado: estado e nao-observado e
# flags_observadas fica vazia. Alegar taint (ou ausencia dele) e FAIL.
TAINT_CONSEQUENCIAS = (
    ("E", "modulo-sem-assinatura"),
    ("F", "carga-forcada"),
    ("O", "modulo-out-of-tree"),
)

CARREGAMENTO = {
    "modulos_carregados": [],
    "modulos_alegados": [],
    "insmod": "nao_invocado",
    "modprobe": "nao_invocado",
    "finit_module": "nao_invocado",
    "proc_modules": "nao_lido",
    "lsmod": "nao_executado",
}

# Unica referencia externa permitida: ccci_ccif ausente no 6.6. Papel e
# somente-referencia: estado no 7.3 segue null (nao alega presente nem
# ausente), nao transfere prova e nao alega carregamento algum.
REFERENCIA = {
    "nome": "ccci_ccif",
    "kernel_referencia": "6.6",
    "estado_referencia": "ausente",
    "papel": "somente-referencia",
    "estado_7_3": None,
    "transfere_prova": False,
    "carregamento_alegado": False,
    "evidencia_faltante": "conferir arvore 7.3 real em lane dona",
}


def plano_pass():
    """Plano de referencia (fixture pass) construido das tabelas."""
    return {
        "lane": LANE, "kernel": KERNEL, "device": DEVICE, "soc": SOC,
        "hw": 0, "executar": False, "authorizes": False,
        "flashable": False, "nao_flashable": True,
        "acoes_agora": [], "proibidos": list(PROIBIDOS),
        "nulos": [{
            "simbolo": s, "valor": None, "motivo": m, "dono": d,
            "gate": g, "bloqueia_promocao": b,
            "evidencia_faltante": "resolver null via gate declarado",
        } for s, (m, d, g, b) in sorted(NULOS.items())],
        "vermagic": {
            "estado": "nao_medido", "alegado": False, "string": None,
            "componentes": [{
                "nome": n, "valor": None, "estado": "nao_alegado",
            } for n in VERMAGIC_COMPONENTES],
            "evidencia_faltante": "medir em build 7.3 real, lane propria",
        },
        "taint": {
            "estado": "nao_observado", "alegado": False,
            "flags_observadas": [],
            "consequencias_desenho": [{
                "flag": f, "causa": c, "estado": "hipotese-nao-observada",
            } for f, c in TAINT_CONSEQUENCIAS],
            "evidencia_faltante": "observar so com kernel rodando e OK",
        },
        "carregamento": dict(CARREGAMENTO,
                             modulos_carregados=[],
                             modulos_alegados=[]),
        "referencias": [dict(REFERENCIA)],
    }
