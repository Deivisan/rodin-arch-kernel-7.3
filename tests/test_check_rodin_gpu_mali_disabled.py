#!/usr/bin/env python3
"""Testes do checker GPU Mali MT6899 (lane drivers-extra 01/10).

Fixtures sinteticas minimas; nenhum rate/OPP/provider real e afirmado.
Os providers "completos" abaixo sao phandles ficticios so para provar
que o gate e estrutural (flip sem provider reprova), nao prova de HW.
"""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-gpu-mali-disabled.py"

spec = importlib.util.spec_from_file_location("gpu_checker", CHECKER)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

GPU = """
gpu: gpu@13000000 {
\tcompatible = "mediatek,mt6899-mali", "arm,mali-valhall-csf";
\treg = <0 0x13000000 0 0x480000>;
\tinterrupts = <GIC_SPI 648 IRQ_TYPE_LEVEL_HIGH>,
\t             <GIC_SPI 647 IRQ_TYPE_LEVEL_HIGH>,
\t             <GIC_SPI 646 IRQ_TYPE_LEVEL_HIGH>,
\t             <GIC_SPI 649 IRQ_TYPE_LEVEL_HIGH>,
\t             <GIC_SPI 650 IRQ_TYPE_LEVEL_HIGH>,
\t             <GIC_SPI 654 IRQ_TYPE_LEVEL_HIGH>;
\tl2-hash-values = <0xb 0xe 0x0>;
\tsystem-coherency = <0>;
\tstatus = "disabled";
};
"""
RODIN = '&gpu {\n\tstatus = "disabled";\n};\n'
# Binding real e gated (fora da arvore ate providers reais); fixture
# sintetica minima com o required que o checker exige.
BINDING_TEXT = """title: fixture
properties:
  compatible:
    items:
      - const: mediatek,mt6899-mali
      - const: arm,mali-valhall-csf
required:
  - compatible
  - reg
  - interrupts
  - clocks
  - clock-names
  - mali-supply
  - power-domains
  - iommus
  - operating-points-v2
  - interrupt-names
"""

PROVIDERS = {
    "clocks": "clocks = <&clk_ficticio 1>;",
    "clock-names": 'clock-names = "core";',
    "mali-supply": "mali-supply = <&reg_ficticio>;",
    "power-domains": "power-domains = <&pd_ficticio 0>;",
    "iommus": "iommus = <&iommu_ficticio 0>;",
    "operating-points-v2": "operating-points-v2 = <&opp_ficticio>;",
    "interrupt-names": ('interrupt-names = "job", "mmu", "gpu", '
                        '"event", "pwr", "gpueb-mbox1";'),
}


def gpu_with(extra="", status="disabled"):
    return GPU.replace('status = "disabled";',
                       extra + f'\n\tstatus = "{status}";')


def rodin_with(status="disabled"):
    return f'&gpu {{\n\tstatus = "{status}";\n}};\n'


class TestGpuMaliChecker(unittest.TestCase):
    def errs(self, gpu=GPU, rodin=RODIN, binding=BINDING_TEXT):
        return mod.validate(gpu, rodin, binding)

    def test_base_disabled_sem_provider_pass(self):
        self.assertEqual(self.errs(), [])

    def test_flip_okay_dtsi_sem_providers_fail(self):
        self.assertTrue(self.errs(gpu=gpu_with(status="okay"),
                                  rodin=rodin_with("okay")))

    def test_flip_okay_so_no_rodin_fail(self):
        errs = self.errs(rodin=rodin_with("okay"))
        self.assertTrue(any("divergente" in e for e in errs), errs)

    def test_flip_okay_so_no_dtsi_fail(self):
        errs = self.errs(gpu=gpu_with(status="okay"))
        self.assertTrue(any("divergente" in e for e in errs), errs)

    def test_okay_faltando_cada_provider_fail(self):
        for missing in PROVIDERS:
            with self.subTest(missing=missing):
                extra = "\n\t".join(
                    v for k, v in PROVIDERS.items() if k != missing)
                errs = self.errs(gpu=gpu_with(extra, "okay"),
                                 rodin=rodin_with("okay"))
                self.assertTrue(any(missing in e for e in errs), errs)

    def test_okay_com_todos_providers_estrutural_pass(self):
        # Gate estrutural apenas; NAO e prova de HW nem autorizacao.
        extra = "\n\t".join(PROVIDERS.values())
        self.assertEqual(self.errs(gpu=gpu_with(extra, "okay"),
                                   rodin=rodin_with("okay")), [])

    def test_disabled_com_provider_inventado_fail(self):
        for name, line in PROVIDERS.items():
            with self.subTest(provider=name):
                self.assertTrue(self.errs(gpu=gpu_with(line)))

    def test_provider_comentado_nao_satisfaz_okay(self):
        extra = "/* " + " ".join(PROVIDERS.values()) + " */"
        self.assertTrue(self.errs(gpu=gpu_with(extra, "okay"),
                                  rodin=rodin_with("okay")))

    def test_status_comentado_nao_conta(self):
        gpu = GPU.replace('status = "disabled";',
                          '/* status = "okay"; */\n\tstatus = "disabled";')
        self.assertEqual(self.errs(gpu=gpu), [])

    def test_status_invalido_ausente_duplicado(self):
        for bad in ('status = "ok";', 'status = "false";',
                    'status = "";', ""):
            with self.subTest(bad=bad):
                self.assertTrue(self.errs(
                    gpu=GPU.replace('status = "disabled";', bad)))
        dup = GPU.replace('status = "disabled";',
                          'status = "disabled";\n\tstatus = "disabled";')
        self.assertTrue(self.errs(gpu=dup))
        self.assertTrue(self.errs(rodin="&gpu {\n};\n"))

    def test_deriva_compatible_reg_irq_hash_coerency(self):
        cases = [
            GPU.replace('"mediatek,mt6899-mali", ', ""),
            GPU.replace('"arm,mali-valhall-csf"', '"arm,mali-valhall"'),
            GPU.replace("0x480000", "0x100000"),
            GPU.replace("0x13000000", "0x13010000"),
            GPU.replace("GIC_SPI 648", "GIC_SPI 647"),  # JOB/MMU trocados
            GPU.replace("<GIC_SPI 654 IRQ_TYPE_LEVEL_HIGH>;", ";"),
            GPU.replace("IRQ_TYPE_LEVEL_HIGH>,\n\t             <GIC_SPI 647",
                        "IRQ_TYPE_EDGE_RISING>,\n\t             <GIC_SPI 647"),
            GPU.replace("<0xb 0xe 0x0>", "<0xb 0xe>"),
            GPU.replace("system-coherency = <0>", "system-coherency = <1>"),
        ]
        for i, gpu in enumerate(cases):
            with self.subTest(case=i):
                self.assertTrue(self.errs(gpu=gpu))

    def test_no_duplicado_e_prop_desconhecida(self):
        self.assertTrue(self.errs(gpu=GPU + GPU))
        self.assertTrue(self.errs(gpu=gpu_with("assigned-clock-rates = <1>;")))
        self.assertTrue(self.errs(rodin='&gpu {\n\treg = <0 0 0 0>;\n'
                                        '\tstatus = "disabled";\n};\n'))

    def test_provider_numero_cru_fail(self):
        extra = "\n\t".join(PROVIDERS.values()).replace(
            "clocks = <&clk_ficticio 1>;", "clocks = <12345>;")
        self.assertTrue(self.errs(gpu=gpu_with(extra, "okay"),
                                  rodin=rodin_with("okay")))

    def test_clock_names_contagem_divergente_fail(self):
        extra = "\n\t".join(PROVIDERS.values()).replace(
            'clock-names = "core";', 'clock-names = "core", "stack";')
        self.assertTrue(self.errs(gpu=gpu_with(extra, "okay"),
                                  rodin=rodin_with("okay")))

    def test_interrupt_names_contagem_divergente_fail(self):
        extra = "\n\t".join(PROVIDERS.values()).replace(
            ', "event", "pwr", "gpueb-mbox1"', "")
        self.assertTrue(self.errs(gpu=gpu_with(extra, "okay"),
                                  rodin=rodin_with("okay")))

    def test_binding_gated_ausente_disabled_pass_okay_fail(self):
        self.assertEqual(self.errs(binding=None), [])
        extra = "\n\t".join(PROVIDERS.values())
        self.assertTrue(self.errs(gpu=gpu_with(extra, "okay"),
                                  rodin=rodin_with("okay"),
                                  binding=None))

    def test_binding_ausente_ou_incompleto(self):
        self.assertTrue(self.errs(binding=""))
        self.assertTrue(self.errs(binding="title: x\n"))
        sem_opp = BINDING_TEXT.replace("  - operating-points-v2\n", "")
        self.assertTrue(self.errs(binding=sem_opp))
        sem_compat = BINDING_TEXT.replace("mediatek,mt6899-mali", "x,y")
        self.assertTrue(self.errs(binding=sem_compat))

    def test_arquivo_vazio_e_vazamento(self):
        self.assertTrue(self.errs(gpu=""))
        self.assertTrue(self.errs(rodin=""))
        self.assertTrue(self.errs(gpu=GPU + "/* /home/alguem/x */"))
        self.assertTrue(self.errs(gpu=GPU + "/* 192.168.0.1 */"))

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "gpu.dtsi").write_text(GPU)
            (td / "rodin.dts").write_text(RODIN)
            (td / "binding.yaml").write_text(BINDING_TEXT)
            cmd = [sys.executable, str(CHECKER), "--gpu-dtsi",
                   str(td / "gpu.dtsi"), "--rodin-dts",
                   str(td / "rodin.dts"), "--binding",
                   str(td / "binding.yaml")]
            self.assertEqual(subprocess.run(cmd).returncode, 0)
            (td / "rodin.dts").write_text(rodin_with("okay"))
            self.assertEqual(subprocess.run(cmd).returncode, 1)
            cmd[-1] = str(td / "nao-existe.yaml")
            self.assertEqual(subprocess.run(cmd).returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
