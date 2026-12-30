#!/usr/bin/env python3
"""Binding consys MT6899: toda propriedade definida e obrigatoria.

Lacuna (noite-0850 lane02): o binding definia 11 propriedades do
consys e 4 do wifi (EMI inteira, emi-addr, #address/#size-cells,
#thermal-sensor-cells) sem exigi-las em `required`. Um DTS sem
ppb-emi-offset/ro-*-emi-size/emi-addr passava no dtbs-check mas o
probe de mtk-connsys-mt6899.c rejeita (-EINVAL via
of_property_read_u32) e o gate offline exige todas -- binding era
o elo fraco. DTS e example ja carregam tudo; exigir nao muda o DT.
NAO-FLASHABLE, HW=0: nada aqui habilita no, clock ou firmware.
"""
import copy
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
# No staging da lane o arquivo vive ao lado de work/; no repo, em tests/.
_CANDIDATES = [
    ROOT / "Documentation/devicetree/bindings/net/wireless/"
           "mediatek,mt6899-consys.yaml",
    Path(__file__).resolve().parent / "work/Documentation/devicetree/"
         "bindings/net/wireless/mediatek,mt6899-consys.yaml",
]
BINDING = next((p for p in _CANDIDATES if p.is_file()), _CANDIDATES[0])


def errors(schema):
    errs = []
    top_req = set(schema.get("required") or [])
    missing = set(schema.get("properties") or {}) - top_req
    if missing:
        errs.append(f"consys props definidas nao exigidas: {sorted(missing)}")
    for child in ("wifi@18000000", "connfem"):
        if child not in top_req:
            errs.append(f"consys filho {child} nao exigido")
    for pat, sub in (schema.get("patternProperties") or {}).items():
        miss = set(sub.get("properties") or {}) - set(sub.get("required") or [])
        if miss:
            errs.append(f"{pat} props nao exigidas: {sorted(miss)}")
    # wifi e filho exato em properties (sem pattern wifi@<qualquer>).
    wifi = (schema.get("properties") or {}).get("wifi@18000000") or {}
    miss = set(wifi.get("properties") or {}) - set(wifi.get("required") or [])
    if miss:
        errs.append(f"wifi@18000000 props nao exigidas: {sorted(miss)}")
    return errs


class ConsysBindingRequired(unittest.TestCase):
    def setUp(self):
        self.schema = yaml.safe_load(BINDING.read_text())

    def test_binding_exige_tudo_que_define(self):
        self.assertEqual(errors(self.schema), [])

    def test_mutante_sem_ppb_falha(self):
        mutant = copy.deepcopy(self.schema)
        if "ppb-emi-offset" in (mutant.get("required") or []):
            mutant["required"].remove("ppb-emi-offset")
        self.assertTrue(errors(mutant),
                        "remover ppb-emi-offset de required deve falhar")

    def test_mutante_sem_wifi_emi_falha(self):
        mutant = copy.deepcopy(self.schema)
        wifi = mutant["properties"]["wifi@18000000"]
        if "emi-size" in wifi["required"]:
            wifi["required"].remove("emi-size")
        self.assertTrue(errors(mutant),
                        "remover emi-size do wifi deve falhar")


if __name__ == "__main__":
    unittest.main(verbosity=2)
