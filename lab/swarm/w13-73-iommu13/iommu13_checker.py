#!/usr/bin/env python3
"""w13-73-iommu13: desenho de interrupcoes do IOMMU (NAO-FLASHABLE).

Eixo: GIC sem ITS. Sem ITS nao ha traducao MSI->LPI, logo o desenho
proibe MSI via ITS em qualquer forma (msi-parent, doorbell, vetores
MSI, LPI, eventid) e exige entrega wired SPI tanto para o fault IRQ
do IOMMU quanto para cada consumidor DMA. Descritor sintetico:
nenhum SPI/trigger aqui e fato do MT6899/rodin.
HW=0, authorizes=false, flashable=false.
"""
import json
import sys

LANE = "w13-73-iommu13"
KERNEL = "7.3"
TRIGGERS = {"level_high", "level_low", "edge_rising", "edge_falling"}
# SPIs 1020..1023 sao especiais no GIC (1023 espurio etc.); fora do desenho.
SPI_MIN, SPI_MAX = 32, 1019


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _exact_keys(obj, keys, where, errs):
    if not isinstance(obj, dict):
        errs.append(f"{where}: nao-objeto")
        return False
    if set(obj) != set(keys):
        errs.append(f"{where}: chaves {sorted(obj)} != {sorted(keys)}")
        return False
    return True


def _check_wired_spi(node, where, spi_range, errs):
    """Retorna o SPI se valido, senao None. So wired_spi passa."""
    if not _exact_keys(node, {"type", "spi", "trigger"}, where, errs):
        return None
    ok = True
    if node["type"] != "wired_spi":
        errs.append(f"{where}.type: {node['type']!r} != 'wired_spi' "
                    "(MSI/LPI/ITS proibidos sem ITS)")
        ok = False
    if not _is_int(node["spi"]):
        errs.append(f"{where}.spi: nao-inteiro estrito")
        ok = False
    elif not (SPI_MIN <= node["spi"] <= SPI_MAX):
        errs.append(f"{where}.spi: {node['spi']} fora de SPI "
                    f"[{SPI_MIN},{SPI_MAX}] (SGI/PPI/especial proibido)")
        ok = False
    elif spi_range and not (spi_range[0] <= node["spi"] <= spi_range[1]):
        errs.append(f"{where}.spi: {node['spi']} fora do spi_range do GIC")
        ok = False
    if node["trigger"] not in TRIGGERS:
        errs.append(f"{where}.trigger: {node['trigger']!r} invalido")
        ok = False
    return node["spi"] if ok else None


def validate(doc):
    errs = []
    if not isinstance(doc, dict) or not doc:
        return ["documento vazio/nao-objeto"]
    if not _exact_keys(doc, {"lane", "kernel", "flashable", "authorizes",
                             "hw_evidence", "design", "gic", "iommu",
                             "consumers"}, "doc", errs):
        return errs
    if doc["lane"] != LANE:
        errs.append("lane incorreta")
    if doc["kernel"] != KERNEL:
        errs.append("kernel incorreto")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (NAO-FLASHABLE)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false")
    if not _is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0 (HW=0)")

    # --- desenho: decisoes explicitas, sem fallback silencioso ---
    design = doc["design"]
    if _exact_keys(design, {"interrupt_model", "fault_delivery",
                            "msi_policy", "fallback"}, "design", errs):
        expected = {
            "interrupt_model": "wired_spi_only",
            "fault_delivery": "wired_spi",
            "msi_policy": "prohibited_no_its",
            "fallback": "none_fail_closed",
        }
        for k, v in expected.items():
            if design[k] != v:
                errs.append(f"design.{k}: {design[k]!r} != {v!r}")

    # --- GIC sem ITS: o fato que proibe MSI ---
    spi_range = None
    gic = doc["gic"]
    if _exact_keys(gic, {"model", "its_present", "lpi_supported",
                         "msi_via_its", "spi_range"}, "gic", errs):
        if gic["model"] != "gicv3_no_its":
            errs.append("gic.model deve ser 'gicv3_no_its'")
        for k in ("its_present", "lpi_supported", "msi_via_its"):
            if gic[k] is not False:
                errs.append(f"gic.{k} deve ser false (GIC sem ITS)")
        sr = gic["spi_range"]
        if (isinstance(sr, list) and len(sr) == 2
                and all(_is_int(x) for x in sr)
                and SPI_MIN <= sr[0] <= sr[1] <= SPI_MAX):
            spi_range = (sr[0], sr[1])
        else:
            errs.append("gic.spi_range invalido")

    used_spis = {}

    def claim(spi, where):
        if spi is None:
            return
        if spi in used_spis:
            errs.append(f"SPI {spi} duplicado: {used_spis[spi]} e {where}")
        else:
            used_spis[spi] = where

    # --- IOMMU: fault wired, sem msi-parent/doorbell/traducao MSI ---
    iommu = doc["iommu"]
    if _exact_keys(iommu, {"name", "fault_irq", "msi_parent", "doorbell",
                           "translates_msi"}, "iommu", errs):
        if not isinstance(iommu["name"], str) or not iommu["name"]:
            errs.append("iommu.name vazio/nao-string")
        if iommu["msi_parent"] is not None:
            errs.append("iommu.msi_parent deve ser null (sem ITS)")
        if iommu["doorbell"] is not None:
            errs.append("iommu.doorbell deve ser null (MSI proibido)")
        if iommu["translates_msi"] is not False:
            errs.append("iommu.translates_msi deve ser false")
        claim(_check_wired_spi(iommu["fault_irq"], "iommu.fault_irq",
                               spi_range, errs), "iommu.fault_irq")

    # --- consumidores DMA: idem, zero vetores MSI ---
    consumers = doc["consumers"]
    if not isinstance(consumers, list) or not consumers:
        errs.append("consumers vazio/nao-lista")
        consumers = []
    names = set()
    for i, c in enumerate(consumers):
        where = f"consumers[{i}]"
        if not _exact_keys(c, {"name", "interrupts", "msi_vectors",
                               "msi_parent", "uses_its"}, where, errs):
            continue
        if not isinstance(c["name"], str) or not c["name"]:
            errs.append(f"{where}.name vazio/nao-string")
        elif c["name"] in names:
            errs.append(f"consumidor duplicado: {c['name']}")
        else:
            names.add(c["name"])
        if not _is_int(c["msi_vectors"]) or c["msi_vectors"] != 0:
            errs.append(f"{where}.msi_vectors deve ser inteiro 0")
        if c["msi_parent"] is not None:
            errs.append(f"{where}.msi_parent deve ser null (sem ITS)")
        if c["uses_its"] is not False:
            errs.append(f"{where}.uses_its deve ser false")
        irqs = c["interrupts"]
        if not isinstance(irqs, list) or not irqs:
            errs.append(f"{where}.interrupts vazio/nao-lista")
            continue
        for j, irq in enumerate(irqs):
            claim(_check_wired_spi(irq, f"{where}.interrupts[{j}]",
                                   spi_range, errs),
                  f"{c['name']}.interrupts[{j}]")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: iommu13_checker.py <descritor.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 2
    errs = validate(doc)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS w13-73-iommu13 NAO-FLASHABLE HW=0 authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
