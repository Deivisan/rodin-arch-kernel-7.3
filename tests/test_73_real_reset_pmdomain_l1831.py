#!/usr/bin/env python3
"""Lane1831: checker SCPSYS/HFRPSYS orfao + reset estrangeiro.

NAO-FLASHABLE, HW=0. O furo: scripts/check-rodin-scpsys-hfrp-domains.py
existia mas nada o chamava (mini-build/workflow sem referencia; o teste
dele, test_check_rodin_scpsys_hfrp_domains.py, esta fora do glob
tests/test_73_real_*.py do CI) e mt6899-scpsys.dtsi nao e incluido no
mt6899-rodin.dts compilado, logo a guarda okay==1 do mini-build nunca
ve os controladores. Flip scpsys p/ okay/sem status, ENABLE_ALLOWED=1
ou consumidor sem status referenciando provider disabled passava verde.

Este teste roda no glob real do CI e exige: (1) mini-build.sh chama o
checker no preflight, (2) checker passa na arvore real, (3) mutacoes
negativas reprovam, (4) nenhum RESET_*/POWER_RESET_* estrangeiro ligado
no defconfig alem do RESET_GPIO=m ja presente.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = "scripts/check-rodin-scpsys-hfrp-domains.py"
CALL = 'python3 "$ROOT/scripts/check-rodin-scpsys-hfrp-domains.py" --root "$ROOT"'
SCPSYS = "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi"
HEADER = "drivers/pmdomain/mediatek/mt6899-pm-domains.h"


def run_checker(root):
    return subprocess.run(
        [sys.executable, str(ROOT / CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=60)


class ResetPmdomainL1831(unittest.TestCase):
    def test_mini_build_chama_checker_no_preflight(self):
        mb = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertEqual(mb.count(CALL), 1, "checker scpsys orfao ou duplicado")
        self.assertLess(mb.index(CALL), mb.index('head_pin='),
                        "checker tem que rodar no preflight, antes do fetch/build")
        self.assertTrue((ROOT / CHECKER).is_file())

    def test_checker_passa_na_arvore_real(self):
        r = run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def _mutacao_reprova(self, rel, fn):
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td)
            for p in ("include/dt-bindings/power/mediatek,mt6899-power.h",
                      "Documentation/devicetree/bindings/power/"
                      "mediatek,mt6899-power-controller.yaml",
                      HEADER):
                (dst / p).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / p, dst / p)
            dts = dst / "arch/arm64/boot/dts/mediatek"
            dts.mkdir(parents=True)
            for f in (ROOT / "arch/arm64/boot/dts/mediatek").glob("mt6899*.dts*"):
                shutil.copy(f, dts / f.name)
            alvo = dst / rel
            alvo.write_text(fn(alvo.read_text()))
            r = run_checker(dst)
            self.assertEqual(r.returncode, 1,
                             f"mutacao em {rel} passou: {r.stdout}{r.stderr}")

    def test_negativos(self):
        self._mutacao_reprova(SCPSYS, lambda t: re.sub(
            r'(scpsys: power-controller@1c001000 \{.*?status = )"disabled"',
            r'\1"okay"', t, flags=re.S))
        self._mutacao_reprova(SCPSYS, lambda t: re.sub(
            r'(scpsys: power-controller@1c001000 \{.*?)\tstatus = "disabled";\n',
            r'\1', t, flags=re.S))
        self._mutacao_reprova(HEADER, lambda t: re.sub(
            r"(MT6899_SCPSYS_ENABLE_ALLOWED\s+)0", r"\g<1>1", t))
        self._mutacao_reprova(
            SCPSYS, lambda t: t + '\nfoo { power-domains = <&scpsys 0>; };\n')
        self._mutacao_reprova(
            SCPSYS, lambda t: t + '\nfoo { status = "disabled"; '
                                  'power-domains = <&hfrpsys 1>; };\n')

    def test_sem_reset_estrangeiro_ligado(self):
        dc = (ROOT / "arch/arm64/configs/rodin_defconfig").read_text()
        ligados = re.findall(r"^CONFIG_(?:RESET|POWER_RESET)_\w+=[ym]$",
                             dc, flags=re.M)
        self.assertEqual(ligados, ["CONFIG_RESET_GPIO=m"], ligados)


if __name__ == "__main__":
    unittest.main()
