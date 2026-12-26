# SPDX-License-Identifier: GPL-2.0-only
"""Mutantes obrigados a falhar nomeando o binding/no.

Roda o checker sobre copias temporarias dos schemas + DTS minimos.
Cada mutante quebra uma regra fail-closed: status okay, fechamento
aberto, sem examples, $id errado, compatible removido do enum,
propriedade que arma (clocks) no no DTS, propriedade inventada.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/ci/check-conectividade-schemas.py"
BINDINGS = ROOT / "Documentation/devicetree/bindings"

DTS = """
consys: consys@18000000 { compatible = "mediatek,mt6899-consys";
  reg = <0 0x18000000 0 0x480>; emi-addr = <0>; emi-size = <1>;
  ro-gps-emi-size = <1>; status = "disabled";
  wifi: wifi@18000000 { compatible = "mediatek,wifi";
    reg = <0 0x18000000 0 1>; interrupts = <0 437 4>;
    status = "disabled"; };
  connfem: connfem { compatible = "mediatek,connfem";
    status = "disabled"; }; };
bt: bt@18800000 { compatible = "mediatek,bt";
  reg = <0 0x18800000 0 1>; interrupts = <0 431 4>;
  status = "disabled"; };
mddriver: mddriver@d180000 { compatible = "mediatek,mddriver";
  reg = <0 0x0d180000 0 1>; status = "disabled"; };
ccifdriver: ccifdriver@10209000 { compatible = "mediatek,ccci_ccif";
  reg = <0 0x10209000 0 1>; interrupts = <0 878 4>;
  mediatek,sram-size = <512>; status = "disabled"; };
dpmaif: dpmaif@10014000 { compatible = "mediatek,dpmaif";
  reg = <0 0x10014000 0 0>; status = "disabled"; };
dpmaif_resv_cache_mem: ccci-dpmaif-cache-memory {
  compatible = "mediatek,dpmaif-resv-cache-mem"; size = <0 1>;
  alignment = <0 1>; alloc-ranges = <0 0 0 1>; status = "disabled"; };
dpmaif_resv_nocache_mem: ccci-dpmaif-nocache-memory {
  compatible = "mediatek,dpmaif-resv-nocache-mem"; no-map;
  size = <0 1>; alignment = <0 1>; alloc-ranges = <0 0 0 1>;
  status = "disabled"; };
nfc_nxp: nxp@28 { compatible = "qcom,nq-nci"; reg = <0x28>;
  status = "disabled"; };
ese_p61: p61@0 { compatible = "nxp,p61"; reg = <0>;
  nxp,nfcc = "3-0028"; spi-max-frequency = <8000000>;
  status = "disabled"; };
xiaomi_fingerprint: xiaomi-fingerprint@0 {
  compatible = "xiaomi,xiaomi-fp"; reg = <0>;
  spi-max-frequency = <8000000>; netlink-event = <29>;
  power-type = <1>; status = "disabled"; };
goodix_fp: fingerprint { compatible = "mediatek,goodix-fp";
  status = "disabled"; };
scp: scp@1c400000 { compatible = "mediatek,mt6899-scp";
  reg = <0 0x1c400000 0 1>; reg-names = "sram";
  interrupts = <0 835 4>; interrupt-names = "ipc0";
  mediatek,core-nums = <1>; mediatek,twohart = <1>;
  mediatek,mbox-count = <5>; status = "disabled"; };
sensorhub: sensorhub { compatible = "mediatek,mt6899-sensorhub";
  status = "disabled"; };
aw21024_led: led@30 { compatible = "awinic,aw21024_led";
  reg = <0x30>; status = "disabled"; };
irtx_pwm: irtx-pwm { compatible = "mediatek,irtx-pwm";
  pwm-ch = <0>; pwm-data-invert = <0>; status = "disabled"; };
"""


class ConectividadeSchemas(unittest.TestCase):
    def run_checker(self, mutate=None, dts=DTS):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copytree(BINDINGS, tmp / "bindings")
        (tmp / "dts").mkdir()
        (tmp / "dts/cluster.dtsi").write_text(dts)
        if mutate:
            mutate(tmp / "bindings")
        return subprocess.run(
            [sys.executable, str(CHECKER),
             "--bindings-dir", str(tmp / "bindings"),
             "--dts-dir", str(tmp / "dts")],
            capture_output=True, text=True)

    def edit(self, rel, old, new):
        def mutate(base):
            p = base / rel
            p.write_text(p.read_text().replace(old, new, 1))
        return mutate

    def test_valido_passa(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mutante_status_okay(self):
        r = self.run_checker(self.edit(
            "nfc/qcom,nq-nci.yaml", "const: disabled", "const: okay"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("qcom,nq-nci", r.stdout)

    def test_mutante_fechamento_aberto(self):
        r = self.run_checker(self.edit(
            "soc/mediatek,mt6899-ccci.yaml",
            "unevaluatedProperties: false\n\nexamples:",
            "unevaluatedProperties: true\n\nexamples:"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mt6899-ccci", r.stdout)

    def test_mutante_sem_examples(self):
        def mutate(base):
            p = base / "pwm/mediatek,irtx-pwm.yaml"
            p.write_text(p.read_text().split("\nexamples:")[0] + "\n")
        r = self.run_checker(mutate)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("irtx-pwm", r.stdout)

    def test_mutante_id_errado(self):
        r = self.run_checker(self.edit(
            "leds/awinic,aw21024_led.yaml",
            "schemas/leds/awinic,aw21024_led.yaml#",
            "schemas/leds/awinic,aw21024.yaml#"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("aw21024", r.stdout)

    def test_mutante_compatible_removido(self):
        r = self.run_checker(self.edit(
            "bluetooth/mediatek,mt6899-bt.yaml",
            "const: mediatek,bt", "const: mediatek,bt-x"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mt6899-bt", r.stdout)

    def test_mutante_clocks_no_dts(self):
        dts = DTS.replace('compatible = "mediatek,bt";',
                          'compatible = "mediatek,bt"; clocks = <&x 1>;')
        r = self.run_checker(dts=dts)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("clocks", r.stdout)

    def test_mutante_prop_inventada_no_dts(self):
        dts = DTS.replace('compatible = "xiaomi,xiaomi-fp";',
                          'compatible = "xiaomi,xiaomi-fp"; '
                          'enroll-now;')
        r = self.run_checker(dts=dts)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("enroll-now", r.stdout)


if __name__ == "__main__":
    unittest.main()
