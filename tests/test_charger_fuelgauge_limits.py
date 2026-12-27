"""Charger+fuel-gauge: monitored-battery/limites/OCV DTS<->binding.

Sem monitored-battery, tabela OCV ou limites de design em nenhum
no/binding (HW=0, nada medido); limites onda5 pinados const 0 e
const 0 (unidade tipa uint32; enables $ref uint32); descricao do gauge sem afirmar
status livre no irmao chg (pinado disabled). NAO-FLASHABLE.
"""
import pathlib
import re

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
BIND = "Documentation/devicetree/bindings/power/supply/"
FORBIDDEN = ("monitored-battery", "ocv-capacity",
             "constant-charge-current", "constant-charge-voltage",
             "charge-full-design", "voltage-min-design",
             "energy-full-design")


def load(rel):
    return yaml.safe_load((ROOT / rel).read_text())


def test_sem_monitored_battery_ocv_nem_limites_design():
    for rel in ("arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
                "arch/arm64/boot/dts/mediatek/"
                "mt6899-rodin-charger-onda5.dtsi"):
        body = re.sub(r"/\*.*?\*/", "", (ROOT / rel).read_text(),
                      flags=re.S)
        body = re.sub(r"//.*", "", body)
        for prop in FORBIDDEN:
            assert prop not in body, (rel, prop)
    for name in ("mediatek,mt6375-chg.yaml", "mediatek,mt6375-gauge.yaml",
                 "rodin,charger-onda5-disabled.yaml", "ti,bq25985.yaml",
                 "sc,sc858x-standalone.yaml",
                 "mediatek,mt6363-charger.yaml"):
        doc = load(BIND + name)
        assert doc["unevaluatedProperties"] is False, name
        for prop in doc["properties"]:
            assert not prop.startswith(FORBIDDEN), (name, prop)


def test_limites_onda5_tipados_e_zero():
    doc = load(BIND + "rodin,charger-onda5-disabled.yaml")
    for name, spec in doc["properties"].items():
        if name.startswith("rodin,"):
            if name.endswith(("-microamp", "-microvolt")):
                # sufixo de unidade ja tipa uint32 (meta-schema
                # rejeita $ref); pin zero continua.
                assert "$ref" not in spec, name
            else:
                assert spec["$ref"] == \
                    "/schemas/types.yaml#/definitions/uint32", name
            assert spec["const"] == 0, name
    dts = (ROOT / "arch/arm64/boot/dts/mediatek/"
           "mt6899-rodin-charger-onda5.dtsi").read_text()
    props = re.findall(r"(rodin,[\w-]+) = <(\d+)>;", dts)
    assert sorted(p for p, _ in props) == sorted(
        r for r in doc["required"] if r.startswith("rodin,"))
    assert all(v == "0" for _, v in props)


def test_gauge_descricao_consistente_com_chg():
    chg = load(BIND + "mediatek,mt6375-chg.yaml")
    assert chg["properties"]["status"] == {"const": "disabled"}
    gauge = (ROOT / BIND / "mediatek,mt6375-gauge.yaml").read_text()
    assert "unconstrained" not in gauge
    assert "524f775" not in gauge


if __name__ == "__main__":
    test_sem_monitored_battery_ocv_nem_limites_design()
    test_limites_onda5_tipados_e_zero()
    test_gauge_descricao_consistente_com_chg()
    print("PASS charger/fuelgauge limites const 0 NAO-FLASHABLE")
