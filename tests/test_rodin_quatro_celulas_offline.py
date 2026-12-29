#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes flip das 4 celulas nao (lane12): arvore real PASS,
cada flip (pin/okay/Panfrost/SUSPEND/binding/objeto/nm) FAIL.
NAO-FLASHABLE, HW=0, sem credito de placar."""
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "quatro", ROOT / "scripts/check-rodin-quatro-celulas-offline.py")
quatro = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(quatro)

ARQUIVOS = [
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "scripts/ci/dt-binding-expected.txt",
    "scripts/ci/mini-build.sh",
    "drivers/gpu/rodin-mt6899-gpu/Kconfig",
]
for c in quatro.CELULAS:
    ARQUIVOS += [f"Documentation/devicetree/bindings/{b}"
                 for b in c["bindings"]]
    ARQUIVOS += [rel for rel, _ in c["dts"]]
ARQUIVOS = sorted(set(ARQUIVOS))


def copia():
    tmp = pathlib.Path(tempfile.mkdtemp())
    for rel in ARQUIVOS:
        dst = tmp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dst)
    return tmp


def muta(tmp, rel, velho, novo):
    p = tmp / rel
    texto = p.read_text()
    assert velho in texto, f"mutante sem alvo: {rel}: {velho}"
    p.write_text(texto.replace(velho, novo, 1))


class TestQuatroCelulas(unittest.TestCase):
    def test_arvore_real_pass(self):
        self.assertEqual(quatro.check(ROOT), [])

    def test_copia_pass(self):
        self.assertEqual(quatro.check(copia()), [])

    def test_flip_pin_cada_celula_fail(self):
        for sym in ("MTK_MT6899_SUSPEND_RODIN", "MTK_MT6899_IOMMU_SMI",
                    "RODIN_MT6899_GPU", "SCSI_UFS_MT6899_GATE",
                    "SUSPEND", "PM_SLEEP", "CPU_IDLE",
                    "ARM_PSCI_CPUIDLE", "DRM_PANFROST"):
            with self.subTest(sym=sym):
                tmp = copia()
                muta(tmp, "arch/arm64/configs/rodin_defconfig",
                     f"# CONFIG_{sym} is not set", f"CONFIG_{sym}=y")
                self.assertTrue(quatro.check(tmp))

    def test_flip_panthor_off_fail(self):
        tmp = copia()
        muta(tmp, "arch/arm64/configs/rodin_defconfig",
             "CONFIG_DRM_PANTHOR=m", "# CONFIG_DRM_PANTHOR is not set")
        self.assertTrue(quatro.check(tmp))

    def test_sem_depends_panfrost_fail(self):
        tmp = copia()
        muta(tmp, "drivers/gpu/rodin-mt6899-gpu/Kconfig",
             "!DRM_PANFROST", "DRM_PANFROST")
        self.assertTrue(quatro.check(tmp))

    def test_flip_okay_cada_dts_fail(self):
        for rel in ("arch/arm64/boot/dts/mediatek/mt6899.dtsi",
                    "arch/arm64/boot/dts/mediatek/mt6899-iommu-smi.dtsi",
                    "arch/arm64/boot/dts/mediatek/mt6899-gpu.dtsi",
                    "arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi"):
            with self.subTest(rel=rel):
                tmp = copia()
                muta(tmp, rel, 'status = "disabled"',
                     'status = "okay"')
                self.assertTrue(quatro.check(tmp))

    def test_binding_fora_do_conjunto_fail(self):
        for b in ("power/mediatek,mt6899-suspend.yaml",
                  "iommu/mediatek,mt6899-smi-larb.yaml",
                  "gpu/mediatek,mt6899-mali.yaml",
                  "ufs/mediatek,mt6899-ufs.yaml"):
            with self.subTest(b=b):
                tmp = copia()
                muta(tmp, "scripts/ci/dt-binding-expected.txt",
                     b + "\n", "")
                self.assertTrue(quatro.check(tmp))

    def test_objeto_fora_de_objects_fail(self):
        for c in quatro.CELULAS:
            with self.subTest(celula=c["nome"]):
                tmp = copia()
                # remove todas as mencoes (OBJECTS + nm) do objeto
                p = tmp / "scripts/ci/mini-build.sh"
                p.write_text(p.read_text().replace(c["obj"], "x.o"))
                self.assertTrue(quatro.check(tmp))

    def test_nm_real_pass_e_mutantes_fail(self):
        tmp = copia()
        nm = pathlib.Path(tempfile.mkdtemp())
        for c in quatro.CELULAS:
            (nm / f"{c['nome']}.nm").write_text(
                f"0000000000000000 t {c['probe']}\n"
                "                 U dev_err\n")
        self.assertEqual(quatro.check(tmp, nm), [])
        # simbolo de atuacao por celula reprova
        proibidos = {"suspend": "suspend_set_ops",
                     "iommu-smi": "iommu_domain_alloc",
                     "gpu": "drm_dev_register",
                     "ufs": "ufshcd_hba_init"}
        for nome, sym in proibidos.items():
            with self.subTest(nome=nome):
                p = nm / f"{nome}.nm"
                original = p.read_text()
                p.write_text(original + f"                 U {sym}\n")
                self.assertTrue(quatro.check(tmp, nm))
                p.write_text(original)
        # probe ausente reprova
        p = nm / "gpu.nm"
        p.write_text("                 U dev_err\n")
        self.assertTrue(quatro.check(tmp, nm))


if __name__ == "__main__":
    unittest.main()
