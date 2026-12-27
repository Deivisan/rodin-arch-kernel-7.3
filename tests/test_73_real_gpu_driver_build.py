"""Objeto GPU skeleton compile-only rodin 7.3 (NAO-FLASHABLE, HW=0).

RODIN_MT6899_GPU tinha pin not-set sem inject/overlay/OBJECTS: o
simbolo nao existia na arvore pinada e a fonte nunca compilava.
Este teste pina o elo inteiro (inject, LATENT, overlay, OBJECTS,
.config not-set exato, zero System.map/.ko) e os pins Panthor=m /
Panfrost+Lima+skeleton off, com mutantes que tem que reprovar no
checker: flip okay, Panfrost=m, Panthor=y, skeleton=y, default m,
ioremap na fonte e remover LATENT/OBJECTS/inject/fragmento.
Compilar nao e habilitar: no disabled, probe recusa, HW=0.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "gpu_driver_build",
    ROOT / "scripts/check-rodin-gpu-driver-build.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def texts():
    return {rel: (ROOT / rel).read_text() for rel in checker.FILES}


class TestGpuDriverBuild(unittest.TestCase):
    def test_base_passa(self):
        self.assertEqual(checker.check(texts()), [])

    def test_mutantes_reprovam(self):
        defc = "arch/arm64/configs/rodin_defconfig"
        frag = "arch/arm64/configs/rodin-73-gpu-panthor.config"
        dtsi = "arch/arm64/boot/dts/mediatek/mt6899-gpu.dtsi"
        kcfg = "drivers/gpu/rodin-mt6899-gpu/Kconfig"
        src = "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c"
        hdr = "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.h"
        inj = "scripts/ci/inject_mt6899_overlay.py"
        mini = "scripts/ci/mini-build.sh"
        mkfrag = "drivers/gpu/Makefile.rodin-mt6899-gpu"
        mutants = [
            ("flip okay", dtsi, 'status = "disabled";',
             'status = "okay";'),
            ("panfrost=m", defc, "# CONFIG_DRM_PANFROST is not set",
             "CONFIG_DRM_PANFROST=m"),
            ("panthor=y", defc, "CONFIG_DRM_PANTHOR=m",
             "CONFIG_DRM_PANTHOR=y"),
            ("panthor some do fragmento", frag,
             "CONFIG_DRM_PANTHOR=m\n", ""),
            ("skeleton=y", defc,
             "# CONFIG_RODIN_MT6899_GPU is not set",
             "CONFIG_RODIN_MT6899_GPU=y"),
            ("skeleton=m fragmento", frag,
             "# CONFIG_RODIN_MT6899_GPU is not set",
             "CONFIG_RODIN_MT6899_GPU=m"),
            ("default m", kcfg, "default n", "default m"),
            ("ioremap", src,
             "\treturn rodin_mt6899_gpu_probe_gate(&gpu.deps);",
             "\t(void)ioremap(0x13000000, 0x480000);\n"
             "\treturn rodin_mt6899_gpu_probe_gate(&gpu.deps);"),
            ("sem inject kconfig", inj,
             '"drivers/gpu/rodin-mt6899-gpu/Kconfig"',
             '"drivers/gpu/rodin-mt6899-gpu/Kconfig.x"'),
            ("sem fragmento obj-", mkfrag,
             "obj-$(CONFIG_RODIN_MT6899_GPU) += rodin-mt6899-gpu/",
             "# removido"),
            ("sem OBJECTS", mini,
             "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.o",
             "drivers/gpu/rodin-mt6899-gpu/removido.o"),
            ("sem LATENT", mini, '"RODIN_MT6899_GPU|',
             '"RODIN_MT6899_GPU_REMOVIDO|'),
            ("sem pin .config", mini,
             '"# CONFIG_RODIN_MT6899_GPU is not set" "$OUT/.config"',
             '"# CONFIG_RODIN_MT6899_GPU is not set" "$DEFCONFIG"'),
            ("sem guarda .ko", mini, "rodin_mt6899_gpu.ko",
             "removido.ko"),
            ("checker orfao", mini,
             "check-rodin-gpu-driver-build.py",
             "checker-removido.py"),
            ("latentes 41->40", mini,
             '"${#latent_all[@]}" -ne 41',
             '"${#latent_all[@]}" -ne 40'),
            ("checkpatch 60->59", mini,
             '"${#checkpatch_files[@]}" -ne 60',
             '"${#checkpatch_files[@]}" -ne 59'),
            ("compatible csf real", src,
             '{ .compatible = "mediatek,mt6899-mali-gpu-skeleton" },',
             '{ .compatible = "mediatek,mt6899-mali-gpu-skeleton" },\n'
             '\t{ .compatible = "arm,mali-valhall-csf" },'),
            ("writel", src,
             "\treturn rodin_mt6899_gpu_probe_gate(&gpu.deps);",
             "\twritel(0, NULL);\n"
             "\treturn rodin_mt6899_gpu_probe_gate(&gpu.deps);"),
            ("clk_get", src,
             "\treturn rodin_mt6899_gpu_probe_gate(&gpu.deps);",
             "\t(void)clk_get(NULL, NULL);\n"
             "\treturn rodin_mt6899_gpu_probe_gate(&gpu.deps);"),
            ("probe return 0", src,
             "return rodin_mt6899_gpu_probe_gate(&gpu.deps);",
             "return 0;"),
            ("gate return (0)", hdr,
             "return -RODIN_GPU_EOPNOTSUPP;",
             "return (0);"),
            ("select panfrost", kcfg, "default n",
             "default n\n\tselect DRM_PANFROST"),
        ]
        for name, rel, old, new in mutants:
            with self.subTest(mutante=name):
                mutated = texts()
                self.assertIn(old, mutated[rel],
                              f"{name}: ancora do mutante sumiu")
                mutated[rel] = mutated[rel].replace(old, new, 1)
                self.assertNotEqual(
                    checker.check(mutated), [],
                    f"mutante {name} passou no checker")


if __name__ == "__main__":
    unittest.main()
