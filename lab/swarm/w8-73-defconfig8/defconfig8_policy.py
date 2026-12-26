"""Politica da lane w8-73-defconfig8: composicao de fragmentos defconfig.

Eixo: algebra de composicao (precedencia entre camadas), nao a allowlist
de um fragmento unico (w1-73-defconfig) nem decisoes RR/consumidores/
custo (lanes cfg). Offline, HW=0, NAO-FLASHABLE.
"""

LANE = "w8-73-defconfig8"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "MT6899"

TETO = "COMPOSICAO_PROPOSTA_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEADO = "BLOQUEADO_DEFCONFIG8_7_3"

PROIBIDOS = ["fastboot", "flash", "force-push", "merge-main", "reboot",
             "ufs-write"]

# Ordem de precedencia: camada posterior vence (last-wins), como no
# merge_config.sh. Ausencia numa camada NAO sobrescreve; "n" explicito
# (not-set) sobrescreve sim. Essa distincao e o coracao da lane.
CAMADAS = ["base-arch", "rodin-soc", "rodin-hardening", "rodin-selo"]

# simbolo -> tipo Kconfig (bool nunca aceita "m")
SIMBOLOS = {
    "ARCH_MEDIATEK": "bool",
    "ARM64": "bool",
    "COMMON_CLK_MEDIATEK": "tristate",
    "DEBUG_INFO": "bool",
    "DEVMEM": "bool",
    "DRM_MEDIATEK": "tristate",
    "LOCALVERSION": "string",
    "MMC_MTK": "tristate",
    "MODULES": "bool",
    "MTK_IOMMU": "tristate",
    "NR_CPUS": "int",
    "PINCTRL_MEDIATEK": "tristate",
    "SERIAL_8250": "tristate",
    "SERIAL_8250_CONSOLE": "bool",
    "SND_SOC_MEDIATEK": "tristate",
    "STRICT_DEVMEM": "bool",
    "THERMAL": "tristate",
    "USB_MTU3": "tristate",
}

# Invariantes do resultado resolvido (pos-composicao), nao de cada camada:
# uma camada generica pode ligar DEVMEM desde que o hardening desligue.
FINAL_EXATO = {
    "ARCH_MEDIATEK": "y",
    "ARM64": "y",
    "COMMON_CLK_MEDIATEK": "y",
    "DEBUG_INFO": "n",
    "DEVMEM": "n",
    "DRM_MEDIATEK": "y",
    "LOCALVERSION": "-rodin-7.3-nao-flashable",
    "MMC_MTK": "y",
    "MODULES": "y",
    "MTK_IOMMU": "y",
    "NR_CPUS": 8,
    "PINCTRL_MEDIATEK": "y",
    "SERIAL_8250": "y",
    "SERIAL_8250_CONSOLE": "y",
    "SND_SOC_MEDIATEK": "m",
    "STRICT_DEVMEM": "y",
    "THERMAL": "y",
    "USB_MTU3": "y",
}

CHAVES_PLANO = {
    "lane", "kernel", "device", "soc", "hw", "nao_flashable", "flashable",
    "executar", "authorizes", "acoes_agora", "proibidos", "camadas",
    "resolvido_declarado", "conflitos_declarados", "hash_canonico",
    "veredito_declarado",
}
