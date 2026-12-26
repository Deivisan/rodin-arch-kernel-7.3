"""Fatos transcritos (identicos w1-w4) p/ w5-73-dt5. NAO-FLASHABLE HW=0."""
# nome, status, driver, binding, clocks_unknown
NODES = [
    ("root", "implicit", "na", "na", False),
    ("cpus8", "implicit", "upstream", "upstream", False),
    ("memory", "implicit", "upstream", "upstream", False),
    ("psci", "implicit", "upstream", "upstream", False),
    ("timer", "implicit", "upstream", "upstream", False),
    ("clk26m", "implicit", "upstream", "upstream", False),
    ("hw_ccf", "disabled", "missing", "missing", True),
    ("topckgen", "disabled", "missing", "missing", True),
    ("apmixedsys", "disabled", "missing", "missing", True),
    ("pericfg_ao", "disabled", "missing", "missing", True),
    ("ufscfg_ao", "disabled", "missing", "missing", True),
    ("ufscfg_pdn", "disabled", "missing", "missing", True),
    ("vlp_cksys", "disabled", "missing", "missing", True),
    ("scpsys", "disabled", "missing", "missing", True),
    ("pio", "disabled", "missing", "missing", True),
    ("gic", "implicit", "upstream", "upstream", False),
    ("uart0", "okay", "fallback", "fallback", False),
    ("watchdog", "implicit", "fallback", "fallback", True),
    ("ufsphy", "disabled", "fallback", "fallback", True),
    ("ufshci", "disabled", "fallback", "fallback", False),
    ("gpu", "disabled", "fallback", "missing", True),
    ("dsi_drm", "absent", "missing", "missing", False),
]
NAMES = [n[0] for n in NODES]
FACTS = {n[0]: {"status": n[1], "driver": n[2], "binding": n[3],
                "clocks_unknown": n[4]} for n in NODES}
# Arestas conhecidas (consumidor -> providers), w2.
KNOWN_EDGES = {"uart0": ["clk26m"],
               "ufshci": ["ufsphy", "topckgen", "ufscfg_ao", "ufscfg_pdn"]}
# Candidatos a provider de clock/power: clk26m (okay-like, upstream) +
# 8 providers disabled da classe de equivalencia da w3. Pressuposto do
# modelo, declarado: expandir o conjunto muda a contagem de incerteza
# (ver evidencia_expandida), nao as invariantes de bloqueio.
CANDIDATES = ["clk26m", "hw_ccf", "topckgen", "apmixedsys",
              "pericfg_ao", "ufscfg_ao", "ufscfg_pdn", "vlp_cksys",
              "scpsys"]
UNKNOWN = [n for n in NAMES if FACTS[n]["clocks_unknown"]]
BLOCKED = [n for n in NAMES if FACTS[n]["status"] in ("disabled", "absent")]
OKAY_LIKE = ("okay", "implicit")
REG_MISSING = ("pio", "dsi_drm")  # sem reg medido (w1); nao inventar
GATES = ["binding_mt6899_upstream", "driver_clock_mt6899",
         "driver_pinctrl", "driver_scpsys",
         "dsi_drm_enderecos_medidos", "deps_desconhecidas_fechadas",
         "prova_hw_73", "ok_do_deivison_flash"]
