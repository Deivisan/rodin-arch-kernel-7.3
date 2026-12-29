#!/usr/bin/env python3
"""TEE/GenZone fail-closed: mutacao overlap/okay-sem-provider FAIL.

NAO-FLASHABLE, HW=0. Copia o subconjunto auditado da arvore real
para tmp e muta; o checker tem que reprovar cada mutacao.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(os.environ.get(
    "RODIN_TREE", Path(__file__).resolve().parent.parent))
CHECKER = ROOT / "scripts/check-rodin-tee-genzone-disabled.py"
SUBSET = (
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-power-failclosed.config",
    "arch/arm64/configs/rodin-73-tee-genzone.config",
    "Documentation/devicetree/bindings/hypervisor/"
    "mediatek,geniezone-hyp.yaml",
    ".github/workflows/ci-guardas.yml",
    "scripts/ci/mini-build.sh",
    "scripts/ci/dt-binding-expected.txt",
)
DTS = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"


def build(tmp, mutate=None):
    root = Path(tmp)
    for rel in SUBSET:
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, dst)
    # demais .dts* reais entram no scan de tokens do checker
    src_dir = ROOT / "arch/arm64/boot/dts/mediatek"
    for f in src_dir.glob("*.dts*"):
        shutil.copy(f, root / "arch/arm64/boot/dts/mediatek")
    cfg_dir = ROOT / "arch/arm64/configs"
    for f in cfg_dir.iterdir():
        if f.is_file():
            shutil.copy(f, root / "arch/arm64/configs")
    if mutate:
        rel, fn = mutate
        p = root / rel
        p.write_text(fn(p.read_text()))
    return root


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True)


class TeeGenzone(unittest.TestCase):
    def check(self, mutate=None):
        with tempfile.TemporaryDirectory() as tmp:
            return run(build(tmp, mutate))

    def test_positivo(self):
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_mutacoes_reprovam(self):
        muts = [
            ("genzone okay sem provider", (DTS, lambda t: t +
             '\n/ { geniezone { compatible = '
             '"mediatek,geniezone-hyp"; status = "okay"; }; };\n')),
            ("genzone disabled com reg inventado", (DTS, lambda t: t +
             '\n/ { geniezone@0 { compatible = '
             '"mediatek,geniezone-hyp"; reg = <0 0x80000000 0 '
             '0x1000000>; status = "disabled"; }; };\n')),
            ("overlap fixo sobre pmsg", (DTS, lambda t: t.replace(
                "\t\tpmsg_mem:",
                "\t\tfake_mem: fake@6ec00000 {\n"
                "\t\t\treg = <0x0 0x6ec00000 0x0 0x100000>;\n"
                "\t\t\tno-map;\n\t\t};\n\t\tpmsg_mem:", 1))),
            ("pool okay via override (alloc overlap pmsg)",
             (DTS, lambda t: t +
              '\n&dpmaif_resv_cache_mem { status = "okay"; };\n')),
            ("ssmr okay sem consumer/provider", (DTS, lambda t: t +
             '\n&ssmr_cma_mem { status = "okay"; };\n')),
            ("consumer memory-region sem provider", (DTS, lambda t: t +
             '\n&uart0 { memory-region = <&ssmr_cma_mem>; };\n')),
            ("gzvm religa no fragmento",
             ("arch/arm64/configs/rodin-73-tee-genzone.config",
              lambda t: t.replace("# CONFIG_MTK_GZVM is not set",
                                  "CONFIG_MTK_GZVM=m"))),
            ("pin gzvm removido do seed",
             ("arch/arm64/configs/seed-off.config",
              lambda t: t.replace("# CONFIG_MTK_GZVM is not set\n",
                                  ""))),
            ("simbolo MTK_GZ padrao ligado em outro fragmento",
             ("arch/arm64/configs/rodin-73-power-failclosed.config",
              lambda t: t + "CONFIG_MTK_GZ_KREE=y\n")),
            ("binding vira okay",
             ("Documentation/devicetree/bindings/hypervisor/"
              "mediatek,geniezone-hyp.yaml",
              lambda t: t.replace("const: disabled",
                                  "const: okay"))),
            ("wiring ci-guardas removido",
             (".github/workflows/ci-guardas.yml",
              lambda t: t.replace(
                  "check-rodin-tee-genzone-disabled.py",
                  "check-removido.py"))),
            ("binding chave duplicada unevaluated true",
             ("Documentation/devicetree/bindings/hypervisor/"
              "mediatek,geniezone-hyp.yaml",
              lambda t: t + "unevaluatedProperties: true\n")),
            ("binding property extra interrupts",
             ("Documentation/devicetree/bindings/hypervisor/"
              "mediatek,geniezone-hyp.yaml",
              lambda t: t.replace(
                  "\nrequired:",
                  "\n  interrupts: true\n\nrequired:", 1))),
            ("binding required extra reg",
             ("Documentation/devicetree/bindings/hypervisor/"
              "mediatek,geniezone-hyp.yaml",
              lambda t: t.replace("  - status\n",
                                  "  - status\n  - reg\n", 1))),
            ("wiring ci-guardas comentado (delegacao morta)",
             (".github/workflows/ci-guardas.yml",
              lambda t: t.replace(
                  "python3 scripts/"
                  "check-rodin-tee-genzone-disabled.py",
                  "# python3 scripts/"
                  "check-rodin-tee-genzone-disabled.py", 1))),
        ]
        for name, mut in muts:
            with self.subTest(name=name):
                r = self.check(mut)
                self.assertNotEqual(r.returncode, 0,
                                    f"{name} PASSOU: {r.stdout}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
