"""CMDQ/GCE MT6899 fail-closed (NAO-FLASHABLE, HW=0).

Baseline le a arvore real; mutacoes em memoria provam que flip
okay sem clocks/mailbox provider, #mbox-cells upstream, reg/IRQ
trocado, consumidor display, binding frouxo e MTK_CMDQ ligado
reprovam. RODIN_ROOT permite rodar contra staging fora da arvore.
"""
import importlib.util
import os
import pathlib
import unittest

ROOT = pathlib.Path(os.environ.get(
    "RODIN_ROOT", pathlib.Path(__file__).resolve().parent.parent))
DTS = ROOT / "arch/arm64/boot/dts/mediatek"
CFG = ROOT / "arch/arm64/configs"


def load_checker():
    path = ROOT / "scripts/check-rodin-cmdq-gce-disabled.py"
    spec = importlib.util.spec_from_file_location("cmdq_gce", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestCmdqGceDisabled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chk = load_checker()
        cls.base = dict(
            dtsi=(DTS / "mt6899-cmdq-gce.dtsi").read_text(),
            rodin_dts=(DTS / "mt6899-rodin.dts").read_text(),
            binding=(ROOT / "Documentation/devicetree/bindings/"
                     "mailbox/mediatek,mt6899-gce.yaml").read_text(),
            defconfig=(CFG / "rodin_defconfig").read_text(),
            seed=(CFG / "seed-off.config").read_text(),
            fragment=(CFG / "rodin-73-cmdq-gce.config").read_text(),
            mini_build=(ROOT / "scripts/ci/mini-build.sh").read_text(),
            consumers={p.name: p.read_text()
                       for p in sorted(DTS.glob("mt6899*.dts*"))
                       if p.name != "mt6899-cmdq-gce.dtsi"},
        )

    def errors(self, **mut):
        kw = dict(self.base)
        kw.update(mut)
        return self.chk.check_texts(**kw)

    def test_baseline_pass(self):
        self.assertEqual(self.errors(), [])

    def test_okay_sem_clocks_provider_falha(self):
        bad = self.base["dtsi"].replace(
            'status = "disabled";', 'status = "okay";', 1)
        errs = self.errors(dtsi=bad)
        self.assertTrue(any("sem clocks" in e for e in errs), errs)

    def test_okay_com_clocks_inventado_falha(self):
        bad = self.base["dtsi"].replace(
            'status = "disabled";',
            'clocks = <&dispsys_config_clk 3>;\n'
            '\t\t\tstatus = "okay";', 1)
        self.assertTrue(self.errors(dtsi=bad))

    def test_sem_status_falha(self):
        bad = self.base["dtsi"].replace(
            '\t\t\tstatus = "disabled";\n', "", 1)
        self.assertTrue(any("sem status" in e
                            for e in self.errors(dtsi=bad)))

    def test_mbox_cells_upstream_falha(self):
        bad = self.base["dtsi"].replace("#mbox-cells = <3>;",
                                        "#mbox-cells = <2>;", 1)
        self.assertTrue(self.errors(dtsi=bad))

    def test_reg_e_irq_trocados_falham(self):
        for old, new in (("0x1e980000 0x0 0x4000",
                          "0x1e990000 0x0 0x4000"),
                         ("interrupts = <GIC_SPI 666",
                          "interrupts = <GIC_SPI 665")):
            bad = self.base["dtsi"].replace(old, new, 1)
            self.assertTrue(self.errors(dtsi=bad), old)

    def test_consumidor_display_falha(self):
        cons = dict(self.base["consumers"])
        cons["mt6899-fake-disp.dtsi"] = (
            "disp { mboxes = <&gce 0 0 0>; };\n")
        errs = self.errors(consumers=cons)
        self.assertTrue(any("consumidor" in e for e in errs), errs)

    def test_binding_frouxo_falha(self):
        for old, new in (("const: disabled", "enum: [disabled, okay]"),
                         ("  - status\n", ""),
                         ("const: 3", "const: 2")):
            bad = self.base["binding"].replace(old, new, 1)
            self.assertTrue(self.errors(binding=bad), old)

    def test_cmdq_ligado_ou_sem_pin_falha(self):
        for key in ("defconfig", "seed", "fragment"):
            for val in ("CONFIG_MTK_CMDQ=m\n",
                        "CONFIG_MTK_CMDQ=y\n", ""):
                bad = self.base[key].replace(
                    "# CONFIG_MTK_CMDQ is not set\n", val, 1)
                self.assertTrue(self.errors(**{key: bad}),
                                (key, val))

    def test_include_e_mini_build_orfaos_falham(self):
        bad = self.base["rodin_dts"].replace(
            '#include "mt6899-cmdq-gce.dtsi"\n', "", 1)
        self.assertTrue(self.errors(rodin_dts=bad))
        bad = self.base["mini_build"].replace(
            "check-rodin-cmdq-gce-disabled.py", "removido.py")
        self.assertTrue(self.errors(mini_build=bad))


if __name__ == "__main__":
    unittest.main()
