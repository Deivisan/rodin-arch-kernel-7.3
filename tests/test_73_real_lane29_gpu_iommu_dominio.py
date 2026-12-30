#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane29: dominio exato {0,1} gpu/iommu, logica pura host.

NAO-FLASHABLE, HW=0, sem flip, sem credito.  Identidade GPU
G615 x G720 segue ABERTA (issue #17): nada aqui confirma modelo.

Bug fechado (parcial, honesto): o gate GPU recebia flags `int` e
testava truthiness.  Ele nunca retornava 0, mas lixo fora de
{0,1} -- ex. -EPROBE_DEFER gravado em iommu_present, ou 2 em
identity_confirmed -- contava como "presente/confirmado",
mascarando a identidade nao confirmada e engolindo o deferral
do provider (o core nao reagendaria o probe).  O IOMMU nem gate
puro tinha: recusa incondicional sem vocabulario de deps.
Agora os dois gates recusam -EINVAL p/ qualquer flag fora de
{0,1} antes de qualquer decisao, a tabela {0,1} da GPU fica
identica, e o gate IOMMU nunca retorna 0 mesmo com todas as
alegacoes setadas (sem ops portado).  Mutantes: remover o
dominio de qualquer gate e trocar o -EOPNOTSUPP final por 0
tem que reprovar no harness executado.
"""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GPU_H = ROOT / "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.h"
GPU_C = ROOT / "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c"
IOMMU_H = ROOT / "drivers/iommu/mtk-iommu-smi-mt6899.h"
IOMMU_C = ROOT / "drivers/iommu/mtk-iommu-smi-mt6899.c"

HARNESS = r"""
#include <limits.h>
#include <stdio.h>
#include "rodin_mt6899_gpu.h"
#include "mtk-iommu-smi-mt6899.h"

static int fails;
#define CHECK(cond) do { if (!(cond)) { \
	printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #cond); \
	fails++; } } while (0)

/* Contrato antigo da GPU p/ dominio {0,1}: tabela identica. */
static int gpu_old(const struct rodin_mt6899_gpu_deps *d)
{
	if (!d->identity_confirmed)
		return -95;
	if (!d->node_valid || !d->reg_valid || !d->irq_valid)
		return -22;
	if (!d->power_domain_present || !d->clk_present ||
	    !d->opp_table_present || !d->iommu_present ||
	    !d->supply_present)
		return -517;
	return -95;
}

int main(void)
{
	static const int lixo[] = { -19, -1, 2, -517, INT_MAX, INT_MIN };
	unsigned int i, f;
	int bits;

	/* GPU: lixo em qualquer dos 9 campos fecha -EINVAL. */
	for (f = 0; f < 9; f++)
		for (i = 0; i < sizeof(lixo) / sizeof(lixo[0]); i++) {
			struct rodin_mt6899_gpu_deps d =
				{ 1, 1, 1, 1, 1, 1, 1, 1, 1 };
			((int *)&d)[f] = lixo[i];
			CHECK(rodin_mt6899_gpu_probe_gate(&d) == -22);
		}
	/* GPU: tabela {0,1} completa (512) identica e nunca 0. */
	for (bits = 0; bits < 512; bits++) {
		struct rodin_mt6899_gpu_deps d;
		for (f = 0; f < 9; f++)
			((int *)&d)[f] = (bits >> f) & 1;
		CHECK(rodin_mt6899_gpu_probe_gate(&d) == gpu_old(&d));
		CHECK(rodin_mt6899_gpu_probe_gate(&d) != 0);
	}
	CHECK(rodin_mt6899_gpu_probe_gate(0) == -19);
	/* Identidade 0 exato recusa -EOPNOTSUPP antes de provider. */
	{
		struct rodin_mt6899_gpu_deps d = { 0 };
		CHECK(rodin_mt6899_gpu_probe_gate(&d) == -95);
	}

	/* IOMMU: lixo em qualquer dos 6 campos fecha -EINVAL. */
	for (f = 0; f < 6; f++)
		for (i = 0; i < sizeof(lixo) / sizeof(lixo[0]); i++) {
			struct mtk_iommu_smi_mt6899_deps d =
				{ 1, 1, 1, 1, 1, 1 };
			((int *)&d)[f] = lixo[i];
			CHECK(mtk_iommu_smi_mt6899_probe_gate(&d) == -22);
		}
	/* IOMMU: {0,1} completo (64) nunca 0; contrato por campo. */
	for (bits = 0; bits < 64; bits++) {
		struct mtk_iommu_smi_mt6899_deps d;
		for (f = 0; f < 6; f++)
			((int *)&d)[f] = (bits >> f) & 1;
		CHECK(mtk_iommu_smi_mt6899_probe_gate(&d) != 0);
	}
	CHECK(mtk_iommu_smi_mt6899_probe_gate(0) == -19);
	{
		struct mtk_iommu_smi_mt6899_deps d = { 0 };
		CHECK(mtk_iommu_smi_mt6899_probe_gate(&d) == -19);
		d.node_available = 1;
		CHECK(mtk_iommu_smi_mt6899_probe_gate(&d) == -517);
		d.clk_present = 1;
		d.power_domain_present = 1;
		d.smi_supply_present = 1;
		CHECK(mtk_iommu_smi_mt6899_probe_gate(&d) == -95);
		d.larb_ports_proven = 1;
		d.reg_irq_data_proven = 1;
		/* Tudo alegado, sem ops portado: segue fechado. */
		CHECK(mtk_iommu_smi_mt6899_probe_gate(&d) == -95);
	}

	printf(fails ? "HARNESS FAIL %d\n" : "HARNESS PASS\n", fails);
	return fails != 0;
}
"""


def run_harness(gpu_h, iommu_h):
    cc = shutil.which("cc") or shutil.which("gcc")
    assert cc, "sem compilador host p/ harness"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        (td / "rodin_mt6899_gpu.h").write_text(gpu_h)
        (td / "mtk-iommu-smi-mt6899.h").write_text(iommu_h)
        (td / "harness.c").write_text(HARNESS)
        build = subprocess.run(
            [cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
             "-o", str(td / "harness"), str(td / "harness.c")],
            capture_output=True, text=True)
        assert build.returncode == 0, build.stderr
        return subprocess.run([str(td / "harness")],
                              capture_output=True, text=True)


class Lane29GpuIommuDominio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gpu_h = GPU_H.read_text()
        cls.iommu_h = IOMMU_H.read_text()

    def test_harness_baseline_passa(self):
        r = run_harness(self.gpu_h, self.iommu_h)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("HARNESS PASS", r.stdout)

    def test_mutante_sem_dominio_gpu_reprova(self):
        mut = self.gpu_h.replace(
            "if ((deps->identity_confirmed & ~1) ||", "if (0 ||", 1)
        # dominio inteiro neutralizado: condicao vira sempre falsa
        mut = mut.replace("& ~1)", "& 0)")
        self.assertNotEqual(mut, self.gpu_h)
        r = run_harness(mut, self.iommu_h)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("FAIL", r.stdout)

    def test_mutante_sem_dominio_iommu_reprova(self):
        mut = self.iommu_h.replace("& ~1)", "& 0)")
        self.assertNotEqual(mut, self.iommu_h)
        r = run_harness(self.gpu_h, mut)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("FAIL", r.stdout)

    def test_mutante_sucesso_final_reprova(self):
        for nome, gpu_h, iommu_h in (
                ("gpu", self.gpu_h.replace(
                    "return -RODIN_GPU_EOPNOTSUPP;\n}\n",
                    "return 0;\n}\n", 1), self.iommu_h),
                ("iommu", self.gpu_h, self.iommu_h.replace(
                    "return -MT6899_IOMMU_SMI_EOPNOTSUPP;\n}\n",
                    "return 0;\n}\n", 1))):
            with self.subTest(mutante=nome):
                self.assertTrue("return 0;" in gpu_h or
                                "return 0;" in iommu_h)
                r = run_harness(gpu_h, iommu_h)
                self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_sem_flip_sem_identidade_forcada(self):
        gpu_c = GPU_C.read_text()
        iommu_c = IOMMU_C.read_text()
        # Identidade segue nao confirmada no probe (G615 x G720).
        self.assertIn("gpu.deps.identity_confirmed = 0;", gpu_c)
        self.assertNotIn("identity_confirmed = 1", gpu_c + self.gpu_h)
        # IOMMU: alegacoes zero, delega ao gate, sem sucesso.
        self.assertEqual(
            iommu_c.count(
                "struct mtk_iommu_smi_mt6899_deps deps = { 0 };"), 1)
        self.assertEqual(
            iommu_c.count(
                "return mtk_iommu_smi_mt6899_probe_gate(&deps);"), 1)
        self.assertNotIn("return 0;", iommu_c + self.iommu_h)
        self.assertNotIn("return 0;", gpu_c + self.gpu_h)


if __name__ == "__main__":
    unittest.main()
