#!/usr/bin/env python3
"""Testes do gate EMI-MPU x reserved-memory (fail-closed, HW=0).

Rodar: python3 -B -m unittest tests.test_73_real_emi_mpu -v
(nome test_73_real_* = glob do run-lane-tests.sh, sem explicito).

Mutacoes centrais: regiao MPU sobreposta (mesmo com donos
validos) e regiao sem dono/fora da janela do dono reprovam com
motivo especifico; regiao bem-formada tambem reprova (sem
provider/binding/driver provado, tabela nao habilita);
CONFIG_MTK_DEVAPC=y e compatible devapc/emi-mpu reprovam.
No/label devapc/emi-mpu sem compatible, fragmento com pin
duplicado =m+=y, simbolo EMI_MPU no seed-off e "no-map-extra"
no pmsg tambem reprovam (escapavam do checker anterior).
"""
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-emi-mpu.py"
spec = importlib.util.spec_from_file_location("emi_mpu", CHECKER)
emi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(emi)

# reserved-memory verbatim da main (mt6899-rodin.dts), so o no.
RODIN = """
/ {
	memory@40000000 {
		device_type = "memory";
		reg = <0 0x40000000 0 0x40000000>;
	};
	reserved-memory {
		#address-cells = <2>;
		#size-cells = <2>;
		ranges;
		mkp_mem: mkp-kernel-code-protection-memory {
			compatible = "mkp-kernel-protection";
			size = <0x0 0x10000>;
			alloc-ranges = <0x0 0x40000000 0x0 0x10000>;
			status = "disabled";
		};
		dpmaif_resv_cache_mem: ccci-dpmaif-cache-memory {
			compatible = "mediatek,dpmaif-resv-cache-mem";
			size = <0x0 0x00190000>;
			alignment = <0x0 0x10000>;
			alloc-ranges = <0x0 0x40000000 0x0 0xf0000000>;
			status = "disabled";
		};
		dpmaif_resv_nocache_mem: ccci-dpmaif-nocache-memory {
			compatible = "mediatek,dpmaif-resv-nocache-mem";
			no-map;
			size = <0x0 0x0050000>;
			alignment = <0x0 0x10000>;
			alloc-ranges = <0x0 0x40000000 0x0 0xf0000000>;
			status = "disabled";
		};
		ssmr_cma_mem: ssmr-reserved-cma-memory {
			compatible = "shared-dma-pool";
			reusable;
			size = <0x0 0x10000000>;
			alignment = <0x0 0x1000000>;
			status = "disabled";
		};
		pmsg_mem: pmsg@6ec00000 {
			reg = <0x0 0x6ec00000 0x0 0x410000>;
			no-map;
		};
	};
};
"""
DEFCONFIG = "CONFIG_MTK_DEVAPC=m\n"
SEED_OFF = "CONFIG_MTK_DEVAPC=m\n"
FRAGMENT = "CONFIG_MTK_DEVAPC=m\n"


def region(base, size, owner=None, unit=0):
    own = f"\n\t\tmediatek,mpu-owner = <&{owner}>;" if owner else ""
    return (f"\nemi_mpu: emi-mpu@0 {{\n\tregion@{unit} {{\n"
            f"\t\treg = <0 {base:#x} 0 {size:#x}>;{own}\n\t}};\n}};\n")


class EmiMpuGate(unittest.TestCase):
    def audit(self, extra="", defconfig=DEFCONFIG, seed=SEED_OFF,
              fragment=FRAGMENT, rodin=RODIN):
        return emi.audit({"mt6899-rodin.dts": rodin + extra},
                         defconfig, seed, fragment)

    def test_base_sem_regiao_passa(self):
        errors, info = self.audit()
        self.assertEqual(errors, [])
        self.assertTrue(any("regioes MPU declaradas: 0" in i
                            for i in info))
        self.assertTrue(any("dono pmsg_mem" in i for i in info))

    def test_regiao_sobreposta_falha(self):
        # duas regioes do mesmo dono valido, sobrepostas
        extra = (region(0x6EC00000, 0x100000, "pmsg_mem", 0)
                 + region(0x6EC80000, 0x100000, "pmsg_mem", 1))
        errors, _ = self.audit(extra)
        self.assertTrue(any("sobrepostas" in e for e in errors),
                        errors)

    def test_regiao_sem_dono_falha(self):
        errors, _ = self.audit(region(0x6EC00000, 0x1000))
        self.assertTrue(any("sem dono" in e for e in errors), errors)

    def test_dono_desconhecido_falha(self):
        errors, _ = self.audit(region(0x6EC00000, 0x1000, "inventado"))
        self.assertTrue(any("nao e label" in e for e in errors),
                        errors)

    def test_fora_da_janela_do_dono_falha(self):
        # faixa do pmsg atribuida ao mkp (janela 0x40000000/0x10000)
        errors, _ = self.audit(region(0x6EC00000, 0x1000, "mkp_mem"))
        self.assertTrue(any("fora da janela do dono" in e
                            for e in errors), errors)

    def test_ssmr_sem_alloc_range_falha(self):
        errors, _ = self.audit(region(0x80000000, 0x1000, "ssmr_cma_mem"))
        self.assertTrue(any("nao tem alloc-range" in e
                            for e in errors), errors)

    def test_regiao_bem_formada_nao_habilita(self):
        errors, _ = self.audit(region(0x6EC00000, 0x410000, "pmsg_mem"))
        # no emi-mpu@0 declarado + regiao sem provider: 2 motivos,
        # nenhum deles habilita
        self.assertTrue(any("sem provider/binding/driver provado" in e
                            for e in errors), errors)
        self.assertTrue(any("declarado sem" in e for e in errors),
                        errors)

    def test_compatible_devapc_e_emi_mpu_falham(self):
        for comp in ("mediatek,mt6899-devapc",
                     "mediatek,mt6899-emi-mpu"):
            extra = (f'\ndevapc: devapc@0 {{\n\tcompatible = "{comp}";'
                     '\n\tstatus = "disabled";\n};\n')
            errors, _ = self.audit(extra)
            self.assertTrue(any("sem provider" in e for e in errors),
                            (comp, errors))

    def test_no_devapc_sem_compatible_falha(self):
        # declaracao do no ja e o claim; sem compatible escapava
        extra = ('\ndevapc@10270000 {\n'
                 '\treg = <0 0x10270000 0 0x1000>;\n'
                 '\tstatus = "okay";\n};\n')
        errors, _ = self.audit(extra)
        self.assertTrue(any("declarado sem" in e for e in errors),
                        errors)

    def test_label_emi_mpu_sem_compatible_falha(self):
        extra = '\nemi_mpu: protecao@0 {\n\tstatus = "okay";\n};\n'
        errors, _ = self.audit(extra)
        self.assertTrue(any("declarado sem" in e for e in errors),
                        errors)

    def test_devapc_y_falha(self):
        errors, _ = self.audit(defconfig="CONFIG_MTK_DEVAPC=y\n")
        self.assertTrue(any("CONFIG_MTK_DEVAPC=y" in e
                            for e in errors), errors)

    def test_fragmento_pin_duplicado_m_mais_y_falha(self):
        errors, _ = self.audit(
            fragment="CONFIG_MTK_DEVAPC=m\nCONFIG_MTK_DEVAPC=y\n")
        self.assertTrue(any("pin unico" in e for e in errors), errors)

    def test_seed_off_simbolo_emi_mpu_falha(self):
        errors, _ = self.audit(
            seed="CONFIG_MTK_DEVAPC=m\nCONFIG_MTK_EMI_MPU=y\n")
        self.assertTrue(any("seed-off.config: CONFIG_MTK_EMI_MPU" in e
                            for e in errors), errors)

    def test_pmsg_no_map_extra_nao_e_no_map(self):
        rodin = RODIN.replace("\t\t\tno-map;\n\t\t};\n\t};",
                              "\t\t\tno-map-extra;\n\t\t};\n\t};")
        self.assertNotEqual(rodin, RODIN)
        errors, _ = self.audit(rodin=rodin)
        self.assertTrue(any("pmsg sem no-map" in e for e in errors),
                        errors)

    def test_fragmento_ausente_ou_sem_pin_falha(self):
        errors, _ = self.audit(fragment=None)
        self.assertTrue(any("rodin-73-emi-mpu.config ausente" in e
                            for e in errors), errors)
        errors, _ = self.audit(fragment="# vazio\n")
        self.assertTrue(any("pin unico" in e for e in errors), errors)

    def test_pool_do_dono_habilitado_falha(self):
        rodin = RODIN.replace('status = "disabled";',
                              'status = "okay";', 1)
        errors, _ = self.audit(rodin=rodin)
        self.assertTrue(any("nao esta disabled" in e
                            for e in errors), errors)

    def test_filho_reserved_novo_sem_dono_falha(self):
        rodin = RODIN.replace(
            "\t\tpmsg_mem: pmsg@6ec00000 {",
            "\t\textra: extra-memory {\n"
            "\t\t\tsize = <0x0 0x1000>;\n\t\t};\n"
            "\t\tpmsg_mem: pmsg@6ec00000 {")
        errors, _ = self.audit(rodin=rodin)
        self.assertTrue(any("tabela de donos" in e for e in errors),
                        errors)

    def test_arvore_real_passa(self):
        # na main integrada; no staging da lane a arvore e parcial
        if not (ROOT / "arch/arm64/boot/dts/mediatek"
                / "mt6899-rodin.dts").is_file():
            self.skipTest("staging parcial, sem DTS real")
        r = subprocess.run([sys.executable, "-B", str(CHECKER),
                            "--root", str(ROOT)],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS emi-mpu gate", r.stdout)


if __name__ == "__main__":
    unittest.main()
