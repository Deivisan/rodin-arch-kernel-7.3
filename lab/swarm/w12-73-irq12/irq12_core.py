"""w12-73-irq12 core: desenho IRQ affinity/wake, GIC sem ITS. NAO-FLASHABLE."""
HW = 0
AUTHORIZES = False
FLASHABLE = False
STATUS = "NAO-FLASHABLE"
# Numeros de IRQ/CPU/prioridade desconhecidos: sempre None (null), nunca inventar.
NUMERIC_FIELDS = ("spi", "ppi", "sgi", "intid", "cpu", "affinity_mask",
                  "priority", "gic_dist_base", "gic_redist_base", "its_base",
                  "wake_irq", "eint", "trigger_level")
AFFINITY_POLICIES = frozenset({"unset", "design-only-default",
                               "design-only-per-cluster", "design-only-managed"})
WAKE_POLICIES = frozenset({"unset", "design-only-none", "design-only-wakeirq",
                           "design-only-eint-parent"})
TRIGGERS = frozenset({"unset", "level", "edge"})  # tipo, sem polaridade numerica

def base_plan():
    p = {"status": STATUS, "hw": HW, "authorizes": AUTHORIZES,
         "flashable": FLASHABLE, "its": False,
         "affinity_policy": "unset", "wake_policy": "unset",
         "trigger": "unset"}
    p.update({k: None for k in NUMERIC_FIELDS})
    return p
