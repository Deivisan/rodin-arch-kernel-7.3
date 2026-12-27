"""Reposicao-1742/07: no GICv3 node-scoped, sem ITS/sysirq/cirq.

O checker antigo era substring solta: reg do redistribuidor
driftado, PPI de manutencao trocada, status no GIC ou um no
arm,gic-v3-its/sysirq/cirq novo passavam com CI verde. Este teste
roda o checker na arvore real (PASS) e em mutantes copiados
(FAIL): reg driftado, status disabled no GIC e no ITS orfao.
NAO-FLASHABLE, HW=0/190; passar autoriza nada.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = "scripts/check-rodin-gic-eint.py"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
NEEDED = (
    "drivers/pinctrl/mediatek/mtk-eint-mt6899.h",
    "drivers/pinctrl/mediatek/mtk-eint-mt6899.c",
    "drivers/pinctrl/mediatek/Kconfig.mt6899",
    "arch/arm64/configs/rodin_defconfig",
    "scripts/ci/mini-build.sh",
    CHECKER,
)


def run_checker(root):
    return subprocess.run(
        [sys.executable, str(root / CHECKER), "--root", str(root)],
        capture_output=True, text=True)


class TestGicIrqchipNode(unittest.TestCase):
    def mini_tree(self, tmp):
        root = pathlib.Path(tmp)
        dts_dir = ROOT / "arch/arm64/boot/dts/mediatek"
        for f in sorted(dts_dir.glob("mt6899*.dts*")):
            dst = root / "arch/arm64/boot/dts/mediatek" / f.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dst)
        for rel in NEEDED:
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        return root

    def test_checker_passa_na_arvore_real(self):
        r = run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_mutantes_reprovam(self):
        mutantes = (
            # redistribuidor encolhido: substring 0x0c440000 seguia la
            ("0x0c440000 0 0x200000", "0x0c440000 0 0x100000"),
            # PPI de manutencao trocada
            ("<GIC_PPI 9 IRQ_TYPE_LEVEL_HIGH>",
             "<GIC_PPI 8 IRQ_TYPE_LEVEL_HIGH>"),
            # status no GIC (disabled mataria toda IRQ)
            ('compatible = "arm,gic-v3";',
             'compatible = "arm,gic-v3";\n\t\tstatus = "disabled";'),
            # no ITS orfao sem prova de MSI
            ('compatible = "arm,gic-v3";',
             'compatible = "arm,gic-v3";\n\t\tits: its@c440000 {\n'
             '\t\t\tcompatible = "arm,gic-v3-its";\n'
             '\t\t\tmsi-controller;\n\t\t};'),
        )
        for velho, novo in mutantes:
            with tempfile.TemporaryDirectory() as tmp:
                root = self.mini_tree(tmp)
                p = root / DTSI
                txt = p.read_text()
                self.assertIn(velho, txt)
                p.write_text(txt.replace(velho, novo, 1))
                r = run_checker(root)
                self.assertEqual(r.returncode, 1,
                                 f"mutante {velho!r} passou: {r.stdout}")


if __name__ == "__main__":
    unittest.main()
