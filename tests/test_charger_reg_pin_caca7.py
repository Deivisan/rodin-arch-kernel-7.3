"""Regressao caca7/05: endereco I2C do charger/charge-pump pinado.

mt6375 (0x34), bq25985 (0x6e) e sc858x (0x6f) tinham reg so com
maxItems: 1 -- qualquer endereco (ex. 0x55 do fuel-gauge) passava
no dtbs_check e no checker (que so conta status=disabled).
HW=0, NAO-FLASHABLE; status segue const disabled nos tres.
"""
import pathlib
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
PINS = {
    "Documentation/devicetree/bindings/mfd/mediatek,mt6375.yaml": 0x34,
    "Documentation/devicetree/bindings/power/supply/ti,bq25985.yaml": 0x6E,
    "Documentation/devicetree/bindings/power/supply/sc,sc858x-standalone.yaml": 0x6F,
}


def test_reg_const_pinado():
    for rel, addr in PINS.items():
        doc = yaml.safe_load((ROOT / rel).read_text())
        assert doc["properties"]["reg"] == {"items": [{"const": addr}]}, rel
        assert doc["properties"]["status"] == {"const": "disabled"}, rel
