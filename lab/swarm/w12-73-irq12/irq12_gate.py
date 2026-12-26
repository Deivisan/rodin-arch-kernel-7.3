"""Gate fail-closed w12-73-irq12."""
from irq12_core import STATUS, NUMERIC_FIELDS
from irq12_affinity import check_affinity
from irq12_wake import check_wake
from irq12_gic import check_gic
FORBIDDEN_KEYS = frozenset({"flash", "push", "reboot", "fastboot", "slot",
                            "ufs_write", "mmio_write", "enable_irq",
                            "set_affinity", "irq_set_affinity"})
ALLOWED_KEYS = frozenset({"status", "hw", "authorizes", "flashable", "its",
    "affinity_policy", "wake_policy", "trigger", "managed_rationale",
    "wake_rationale", "wake_enabled", "lpi", "msi", "its_enabled",
    "gicv4", "vlpi"} | set(NUMERIC_FIELDS))

def validate(plan):
    errs = []
    if not isinstance(plan, dict):
        return ["plano nao-dict"]
    extra = set(plan) - ALLOWED_KEYS
    if extra:
        errs.append(f"chaves desconhecidas: {sorted(extra)}")
    if set(plan) & FORBIDDEN_KEYS:
        errs.append("acao proibida presente")
    if plan.get("status") != STATUS:
        errs.append("status != NAO-FLASHABLE")
    if plan.get("hw") != 0 or isinstance(plan.get("hw"), bool):
        errs.append("hw != 0")
    if plan.get("authorizes") is not False:
        errs.append("authorizes != False")
    if plan.get("flashable") is not False:
        errs.append("flashable != False")
    for k in NUMERIC_FIELDS:
        if k not in plan:
            errs.append(f"{k} ausente (deve ser null explicito)")
    check_affinity(plan, errs); check_wake(plan, errs); check_gic(plan, errs)
    return errs

def approved(plan):
    return validate(plan) == []
