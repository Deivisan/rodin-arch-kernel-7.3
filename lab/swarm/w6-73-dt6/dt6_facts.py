"""Fatos transcritos (identicos w1-w5 + reg_present w1) p/ w6-73-dt6.

NAO-FLASHABLE HW=0. reg_present: 15 nos com reg medido (w1); sem reg:
root, cpus8, psci, timer, clk26m, pio, dsi_drm. Nao inventar reg.
"""
# nome, status, driver, binding, clocks_unknown, reg_present
NODES = [
    ("root", "implicit", "na", "na", False, False),
    ("cpus8", "implicit", "upstream", "upstream", False, False),
    ("memory", "implicit", "upstream", "upstream", False, True),
    ("psci", "implicit", "upstream", "upstream", False, False),
    ("timer", "implicit", "upstream", "upstream", False, False),
    ("clk26m", "implicit", "upstream", "upstream", False, False),
    ("hw_ccf", "disabled", "missing", "missing", True, True),
    ("topckgen", "disabled", "missing", "missing", True, True),
    ("apmixedsys", "disabled", "missing", "missing", True, True),
    ("pericfg_ao", "disabled", "missing", "missing", True, True),
    ("ufscfg_ao", "disabled", "missing", "missing", True, True),
    ("ufscfg_pdn", "disabled", "missing", "missing", True, True),
    ("vlp_cksys", "disabled", "missing", "missing", True, True),
    ("scpsys", "disabled", "missing", "missing", True, True),
    ("pio", "disabled", "missing", "missing", True, False),
    ("gic", "implicit", "upstream", "upstream", False, True),
    ("uart0", "okay", "fallback", "fallback", False, True),
    ("watchdog", "implicit", "fallback", "fallback", True, True),
    ("ufsphy", "disabled", "fallback", "fallback", True, True),
    ("ufshci", "disabled", "fallback", "fallback", False, True),
    ("gpu", "disabled", "fallback", "missing", True, True),
    ("dsi_drm", "absent", "missing", "missing", False, False),
]
FIELDS = ["status", "driver", "binding", "clocks_unknown", "reg_present"]
DOMAINS = {
    "status": ["implicit", "okay", "disabled", "absent"],
    "driver": ["na", "upstream", "fallback", "missing"],
    "binding": ["na", "upstream", "fallback", "missing"],
    "clocks_unknown": [False, True],
    "reg_present": [False, True],
}
NAMES = [n[0] for n in NODES]
FACTS = {n[0]: dict(zip(FIELDS, n[1:])) for n in NODES}
KNOWN_EDGES = {"uart0": ["clk26m"],
               "ufshci": ["ufsphy", "topckgen", "ufscfg_ao", "ufscfg_pdn"]}
BLOCKED = [n for n in NAMES if FACTS[n]["status"] in ("disabled", "absent")]
OKAY_LIKE = ("okay", "implicit")
GATES = ["binding_mt6899_upstream", "driver_clock_mt6899",
         "driver_pinctrl", "driver_scpsys",
         "dsi_drm_enderecos_medidos", "deps_desconhecidas_fechadas",
         "prova_hw_73", "ok_do_deivison_flash"]
