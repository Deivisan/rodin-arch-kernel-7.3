"""Affinity: apenas politica de desenho; mascara/CPU numericas proibidas."""
from irq12_core import AFFINITY_POLICIES
def check_affinity(plan, errs):
    if plan.get("affinity_policy") not in AFFINITY_POLICIES:
        errs.append("affinity_policy fora do desenho")
    if plan.get("affinity_mask") is not None:
        errs.append("affinity_mask numerica proibida (null)")
    if plan.get("cpu") is not None:
        errs.append("cpu numerica proibida (null)")
    # managed exige desenho explicito, nao default silencioso
    if plan.get("affinity_policy") == "design-only-managed" and not plan.get("managed_rationale"):
        errs.append("managed sem rationale de desenho")
