"""Wake: apenas politica; wake_irq/eint numericos proibidos, sem enable."""
from irq12_core import WAKE_POLICIES, TRIGGERS
def check_wake(plan, errs):
    if plan.get("wake_policy") not in WAKE_POLICIES:
        errs.append("wake_policy fora do desenho")
    if plan.get("trigger") not in TRIGGERS:
        errs.append("trigger fora do desenho")
    for k in ("wake_irq", "eint", "trigger_level"):
        if plan.get(k) is not None:
            errs.append(f"{k} numerico proibido (null)")
    if plan.get("wake_enabled") is True:
        errs.append("wake_enabled=True proibido sem HW")
    if plan.get("wake_policy") in ("design-only-wakeirq", "design-only-eint-parent") \
            and not plan.get("wake_rationale"):
        errs.append("wake de desenho sem rationale")
