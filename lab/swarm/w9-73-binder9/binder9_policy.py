"""Politica binder9: binder/binderfs no kernel mainline Arch (rodin/MT6899).

Eixo novo (sem lane binder anterior): necessidade real do binder num Arch
puro, sem userspace Android. Binder e so o transporte IPC do kernel; sem
servicemanager/hwservicemanager/vndservicemanager e sem HALs HIDL/AIDL
(ausentes no Arch), nenhum servico existe para falar por ele. Ligar o
simbolo nao cria servico. NAO-FLASHABLE, HW=0, authorizes=false.
"""
LANE = "w9-73-binder9"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "MT6899"
VEREDITO_TETO = "bloqueado-sem-userspace-android-nao-flashable"
NECESSIDADE = "nenhuma-no-arch-puro"
NECESSIDADES = {NECESSIDADE, "condicional-se-waydroid", "condicional-se-hal-vendor"}
# (contexto, dispositivo classico, context manager Android que o governa)
CONTEXTOS = (
    ("binder", "/dev/binder", "servicemanager"),
    ("hwbinder", "/dev/hwbinder", "hwservicemanager"),
    ("vndbinder", "/dev/vndbinder", "vndservicemanager"),
)
# simbolo -> proposta (desenho, nao medido nem aplicado)
CONFIG = (
    ("CONFIG_ANDROID_BINDER_IPC", "desligado-no-arch-puro"),
    ("CONFIG_ANDROID_BINDERFS", "desligado-no-arch-puro"),
    ("CONFIG_ANDROID_BINDER_DEVICES", "padrao-se-um-dia-ativado"),
    ("CONFIG_ANDROID_BINDER_IPC_SELFTEST", "desligado"),
)
PROPOSTAS = {p for _, p in CONFIG}
CENARIOS = ("arch-puro", "waydroid-futuro", "hal-vendor-reaproveitada")
TOP_KEYS = {
    "lane", "kernel", "device", "soc", "flashable", "hw", "authorizes",
    "veredito", "necessidade_real", "contextos", "config", "cenarios",
    "acoes_agora", "servicos_vivos", "aplicado", "medido",
}
CONTEXTO_KEYS = {"nome", "dispositivo", "context_manager",
                 "manager_presente", "servico_vivo", "medido", "lacuna"}
CONFIG_KEYS = {"simbolo", "estado", "proposto", "medido"}
CENARIO_KEYS = {"id", "precondicoes", "presente", "veredito_cenario"}
# Alegacoes proibidas (normalizadas NFKD, sem acento): nada aqui prova
# servico, HAL ou Waydroid vivos; quem afirmar, reprova.
CONTRABANDO = (
    "servico vivo", "servicemanager rodando", "hwservicemanager rodando",
    "hal presente", "hal funcionando", "waydroid rodando",
    "binder funcionando", "binder validado", "flash autorizado",
    "pronto para flash", "hw validado", "contexto ativo",
)
