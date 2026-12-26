"""GIC sem ITS: ITS/LPI/MSI proibidos; bases/prioridade null."""
def check_gic(plan, errs):
    if plan.get("its") is not False:
        errs.append("ITS deve ser False (GIC sem ITS)")
    for k in ("lpi", "msi", "its_enabled", "gicv4", "vlpi"):
        if plan.get(k):
            errs.append(f"{k} proibido sem ITS/HW")
    for k in ("spi", "ppi", "sgi", "intid", "priority",
              "gic_dist_base", "gic_redist_base", "its_base"):
        if plan.get(k) is not None:
            errs.append(f"{k} numerico proibido (null)")
