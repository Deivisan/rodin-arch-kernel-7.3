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
BINDING_TEXT = """$id: http://devicetree.org/schemas/gpu/mediatek,mt6899-mali.yaml#
properties:
  compatible:
    items:
      - const: mediatek,mt6899-mali
      - const: arm,mali-valhall-csf
  reg:
    maxItems: 1
  interrupts:
    minItems: 6
    maxItems: 6
  interrupt-names:
    items:
      - const: job
      - const: mmu
      - const: gpu
      - const: event
      - const: pwr
      - const: gpueb-mbox1
  clocks:
    minItems: 1
  clock-names:
    minItems: 1
  mali-supply: true
  power-domains:
    minItems: 1
  iommus:
    minItems: 1
  operating-points-v2:
    maxItems: 1
  l2-hash-values:
    items:
      - const: 0xb
      - const: 0xe
      - const: 0x0
  system-coherency:
    const: 0
  status:
    enum: [disabled, okay]
required:
  - compatible
  - reg
  - interrupts
  - l2-hash-values
  - system-coherency
  - status
allOf:
  - if:
      properties:
        status: {const: okay}
      required: [status]
    then:
      required: [clocks, clock-names, mali-supply, power-domains,
                 iommus, operating-points-v2, interrupt-names]
  - if:
      properties:
        status: {const: disabled}
      required: [status]
    then:
      not:
        anyOf:
          - required: [clocks]
          - required: [clock-names]
          - required: [mali-supply]
          - required: [power-domains]
          - required: [iommus]
          - required: [operating-points-v2]
          - required: [interrupt-names]
unevaluatedProperties: false
"""
DEFCONFIG = """# CONFIG_DRM_PANFROST is not set
CONFIG_DRM_PANTHOR=m
# CONFIG_DRM_LIMA is not set
# CONFIG_RODIN_MT6899_GPU is not set
# CONFIG_IOMMU_SUPPORT is not set
# CONFIG_MTK_IOMMU is not set
"""
SOC = '#include "mt6899-gpu.dtsi"\n'
RODIN_INC = '#include "mt6899.dtsi"\n' + RODIN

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
        sem_opp = BINDING_TEXT.replace(
            "iommus, operating-points-v2, interrupt-names",
            "iommus, interrupt-names")
        self.assertTrue(self.errs(binding=sem_opp))
        sem_compat = BINDING_TEXT.replace("mediatek,mt6899-mali", "x,y")
        self.assertTrue(self.errs(binding=sem_compat))

    def test_arquivo_vazio_e_vazamento(self):
        self.assertTrue(self.errs(gpu=""))
        self.assertTrue(self.errs(rodin=""))
        self.assertTrue(self.errs(gpu=GPU + "/* /home/alguem/x */"))
        self.assertTrue(self.errs(gpu=GPU + "/* 192.168.0.1 */"))

    def test_flip_escondido_terceiro_arquivo_fail(self):
        for extra in ('&gpu {\n\tstatus = "okay";\n};\n',
                      'gpu: gpu@13000000 {\n\tstatus = "okay";\n};\n',
                      'x { compatible = "mediatek,mt6899-mali"; };\n',
                      '/delete-node/ &gpu;\n'):
            with self.subTest(extra=extra[:20]):
                self.assertTrue(mod.validate(
                    GPU, RODIN, BINDING_TEXT,
                    extra_texts={"mt6899-outro.dtsi": extra}))
        # Comentario em terceiro arquivo nao reprova.
        self.assertEqual(mod.validate(
            GPU, RODIN, BINDING_TEXT,
            extra_texts={"x.dtsi": '/* &gpu { status = "okay"; }; */\n'}),
            [])

    def test_redefinicao_e_delete_fail(self):
        self.assertTrue(self.errs(
            rodin=RODIN + 'gpu: gpu@13000000 {\n'
                          '\tstatus = "okay";\n};\n'))
        self.assertTrue(self.errs(gpu=GPU + '&gpu {\n'
                                            '\tstatus = "okay";\n};\n'))
        for bad in ('&gpu {\n\t/delete-property/ status;\n};\n',
                    RODIN + '/delete-node/ &gpu;\n',
                    RODIN + '/delete-property/ status;\n'):
            with self.subTest(bad=bad[:30]):
                self.assertTrue(self.errs(rodin=bad))

    def test_include_chain_fail(self):
        self.assertEqual(mod.validate(GPU, RODIN_INC, BINDING_TEXT,
                                      soc_text=SOC), [])
        self.assertTrue(mod.validate(GPU, RODIN_INC, BINDING_TEXT,
                                     soc_text="soc {};\n"))
        self.assertTrue(mod.validate(GPU, RODIN_INC, BINDING_TEXT,
                                     soc_text=SOC + SOC))
        self.assertTrue(mod.validate(GPU, RODIN, BINDING_TEXT,
                                     soc_text=SOC))
        self.assertTrue(mod.validate(
            GPU, RODIN_INC, BINDING_TEXT,
            soc_text=SOC + '&gpu {\n\tstatus = "okay";\n};\n'))

    def test_include_fora_do_scan_fail(self):
        # Flip invisivel: cpp/dtc resolve include que o scan nao ve.
        for rodin in (RODIN_INC + '#include "mt6899-gpu-flip.h"\n',
                      RODIN_INC + '#include "../gpu-flip.dtsi"\n',
                      RODIN_INC + '/include/ "gpu-flip.h"\n'):
            with self.subTest(rodin=rodin[-30:]):
                self.assertTrue(mod.validate(
                    GPU, rodin, BINDING_TEXT, soc_text=SOC))
        self.assertTrue(mod.validate(
            GPU, RODIN_INC, BINDING_TEXT,
            soc_text=SOC + "#include <dt-bindings/gpu-flip.h>\n"))
        self.assertTrue(mod.validate(
            GPU, RODIN_INC, BINDING_TEXT, soc_text=SOC,
            extra_texts={"mt6899-clocks.dtsi":
                         '#include "gpu-flip.h"\n'}))
        # Angle allowlistado (unico real da pasta) nao reprova.
        self.assertEqual(mod.validate(
            GPU, RODIN_INC, BINDING_TEXT, soc_text=SOC,
            extra_texts={"mt6899-pinmux.dtsi":
                         "#include <dt-bindings/pinctrl/"
                         "mt6899-pinfunc.h>\n"}), [])

    def test_provider_misto_e_single_phandle_fail(self):
        base = "\n\t".join(PROVIDERS.values())
        for bad in (base.replace("clocks = <&clk_ficticio 1>;",
                                 "clocks = <&clk_ficticio 1>, <12345>;"),
                    base.replace("mali-supply = <&reg_ficticio>;",
                                 "mali-supply = <&a>, <&b>;"),
                    base.replace("operating-points-v2 = <&opp_ficticio>;",
                                 "operating-points-v2 = <&a>, <&b>;"),
                    base.replace('clock-names = "core";',
                                 'clock-names = "";'),
                    base.replace('"job", "mmu"', '"mmu", "job"'),
                    base.replace('"event", "pwr"', '"event", "event"')):
            with self.subTest(bad=bad[:40]):
                self.assertTrue(self.errs(gpu=gpu_with(bad, "okay"),
                                          rodin=rodin_with("okay")))

    def test_irq_extra_cru_e_opp_inventado_fail(self):
        self.assertTrue(self.errs(gpu=GPU.replace(
            "<GIC_SPI 654 IRQ_TYPE_LEVEL_HIGH>;",
            "<GIC_SPI 654 IRQ_TYPE_LEVEL_HIGH>, <0 999 4>;")))
        for bad in ("opp = <&x>; opp-hz = <1>;",
                    "operating-points = <1>;"):
            with self.subTest(bad=bad):
                self.assertTrue(self.errs(gpu=gpu_with(bad)))

    def test_binding_estrutural_fail(self):
        cases = [
            "title: [invalido\n",  # YAML invalido c/ substrings certas
            BINDING_TEXT.replace("unevaluatedProperties: false",
                                 "unevaluatedProperties: true"),
            BINDING_TEXT.replace("gpu/mediatek,mt6899-mali.yaml#",
                                 "gpu/outro.yaml#"),
            # compatible so em comentario nao satisfaz o parse
            BINDING_TEXT.replace("- const: mediatek,mt6899-mali",
                                 "- const: x,y # mediatek,mt6899-mali"),
            BINDING_TEXT.replace("enum: [disabled, okay]",
                                 "const: okay"),
            BINDING_TEXT.replace("  clocks:\n    minItems: 1",
                                 "  clocks: false"),
            # required plano de provider quebra o disabled: proibido
            BINDING_TEXT.replace("  - status\n",
                                 "  - status\n  - clocks\n"),
            BINDING_TEXT + "examples:\n  - |\n"
                           "    gpu { status = \"okay\"; };\n",
            BINDING_TEXT.replace("title:", "opp-hz: 1\ntitle:")
            if "title:" in BINDING_TEXT else BINDING_TEXT + "opp-hz: 1\n",
        ]
        # sem o gate disabled->nenhum provider
        sem_gate = BINDING_TEXT.split("  - if:\n      properties:\n"
                                      "        status: {const: disabled}")[0]
        sem_gate += "unevaluatedProperties: false\n"
        cases.append(sem_gate)
        for i, binding in enumerate(cases):
            with self.subTest(case=i):
                self.assertTrue(self.errs(binding=binding))

    def test_binding_real_do_repo_pass(self):
        real = (ROOT / "Documentation/devicetree/bindings/gpu"
                / "mediatek,mt6899-mali.yaml")
        self.assertTrue(real.is_file(), "binding real ausente")
        self.assertEqual(mod.validate(GPU, RODIN,
                                      real.read_text(encoding="utf-8")),
                         [])

    def test_defconfig_panthor_iommu_pass(self):
        errs = []
        mod.check_defconfig(DEFCONFIG, errs)
        self.assertEqual(errs, [])

    def test_defconfig_mutacoes_fail(self):
        # Decisao onda5: G720 CSF = Panthor=m; Panfrost (JM) e
        # IOMMU/SMI ligados, PANTHOR=y/off, duplicado ou ausente
        # reprovam mesmo com o no DTS disabled.
        cases = [
            DEFCONFIG.replace("CONFIG_DRM_PANTHOR=m",
                              "CONFIG_DRM_PANTHOR=y"),
            DEFCONFIG.replace("CONFIG_DRM_PANTHOR=m",
                              "# CONFIG_DRM_PANTHOR is not set"),
            DEFCONFIG.replace("# CONFIG_DRM_PANFROST is not set",
                              "CONFIG_DRM_PANFROST=m"),
            DEFCONFIG.replace("# CONFIG_IOMMU_SUPPORT is not set",
                              "CONFIG_IOMMU_SUPPORT=y"),
            DEFCONFIG.replace("# CONFIG_MTK_IOMMU is not set",
                              "CONFIG_MTK_IOMMU=y"),
            DEFCONFIG + "CONFIG_DRM_PANTHOR=y\n",
            DEFCONFIG.replace("CONFIG_DRM_PANTHOR=m\n", ""),
            "",
        ]
        for i, text in enumerate(cases):
            with self.subTest(case=i):
                errs = []
                mod.check_defconfig(text, errs)
                self.assertTrue(errs)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "gpu.dtsi").write_text(GPU)
            (td / "rodin.dts").write_text(RODIN_INC)
            (td / "soc.dtsi").write_text(SOC)
            (td / "binding.yaml").write_text(BINDING_TEXT)
            cmd = [sys.executable, str(CHECKER), "--gpu-dtsi",
                   str(td / "gpu.dtsi"), "--rodin-dts",
                   str(td / "rodin.dts"), "--binding",
                   str(td / "binding.yaml"), "--soc-dtsi",
                   str(td / "soc.dtsi"), "--dts-dir", str(td)]
            self.assertEqual(subprocess.run(cmd).returncode, 0)
            (td / "rodin.dts").write_text(
                '#include "mt6899.dtsi"\n' + rodin_with("okay"))
            self.assertEqual(subprocess.run(cmd).returncode, 1)
            # flip escondido em terceiro arquivo da pasta
            (td / "rodin.dts").write_text(RODIN_INC)
            (td / "outro.dtsi").write_text(
                '&gpu {\n\tstatus = "okay";\n};\n')
            self.assertEqual(subprocess.run(cmd).returncode, 1)
            (td / "outro.dtsi").unlink()
            cmd[cmd.index(str(td / "binding.yaml"))] = str(
                td / "nao-existe.yaml")
            self.assertEqual(subprocess.run(cmd).returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
