"""Fatos transcritos das lanes w1/w2/w5-73-dt* (somente leitura).

NAO-FLASHABLE, HW=0. Nenhum fato aqui e evidencia de hardware 7.3.
"""
# 22 nos da matriz w1: status explicito/implicito/disabled/ausente.
NODES = {
    "root": "implicit", "cpus8": "implicit", "memory": "implicit",
    "psci": "implicit", "timer": "implicit", "clk26m": "implicit",
    "gic": "implicit", "watchdog": "implicit", "uart0": "okay",
    "hw_ccf": "disabled", "topckgen": "disabled", "apmixedsys": "disabled",
    "pericfg_ao": "disabled", "ufscfg_ao": "disabled",
    "ufscfg_pdn": "disabled", "vlp_cksys": "disabled",
    "scpsys": "disabled", "pio": "disabled", "ufshci": "disabled",
    "ufsphy": "disabled", "gpu": "disabled", "dsi_drm": "absent",
}
# pode_okay_agora=P na w1 (supplier bindable hoje, no modelo).
BINDABLE = ("root", "cpus8", "psci", "timer", "clk26m", "gic")
# 5 arestas conhecidas da w2: (consumer, supplier).
KNOWN_LINKS = (
    ("uart0", "clk26m"),
    ("ufshci", "ufsphy"), ("ufshci", "topckgen"),
    ("ufshci", "ufscfg_ao"), ("ufshci", "ufscfg_pdn"),
)
# 12 nos com clocks desconhecidos (w2/w5): 11 disabled + watchdog.
UNKNOWN_CLOCK = (
    "hw_ccf", "topckgen", "apmixedsys", "pericfg_ao", "ufscfg_ao",
    "ufscfg_pdn", "vlp_cksys", "scpsys", "pio", "ufsphy", "gpu", "watchdog",
)
# Candidatos a supplier da w5: clk26m + 8 providers disabled.
CANDIDATE_SUPPLIERS = (
    "clk26m", "hw_ccf", "topckgen", "apmixedsys", "pericfg_ao",
    "ufscfg_ao", "ufscfg_pdn", "vlp_cksys", "scpsys",
)
POTENTIAL_UNKNOWN_EDGES = 100  # w5: 2^100 completamentos
BLOCKED_NODES_W2 = 13
BLOCKAGES_W2 = 52
GATES = (
    "binding_mt6899_upstream", "driver_clock_mt6899", "driver_pinctrl",
    "driver_scpsys", "supplier_drivers_ufs", "deps_desconhecidas_fechadas",
    "runtime_pm_provado", "prova_hw_73", "ok_deivison_flash",
)
FORBIDDEN = (
    "managed_link_supplier_disabled_e_seguro",
    "stateless_substitui_ordem_de_probe",
    "sem_link_consumer_proba_seguro",
    "fw_devlink_purge_e_prova_de_independencia",
    "deferred_para_sempre_e_falha_de_probe",
    "habilitar_consumer_antes_do_supplier_ok",
    "pm_runtime_sem_driver_supplier_ok",
    "autoprobe_consumer_garante_probe",
    "ordem_topologica_conhecida_e_ordem_real",
    "link_realizavel_uart_prova_hw",
    "cascade_unbind_medido_em_hw",
    "desenho_de_links_autoriza_enable",
)
