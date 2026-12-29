#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Teste do checker proprio charger:doc (fail-closed, mutante RED)."""
import importlib.util, pathlib, shutil, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/ci/check-rodin-charger-doc.py"

def load_checker():
    spec = importlib.util.spec_from_file_location("charger_doc", CHECKER)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod

def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True)

class ChargerDocCells(unittest.TestCase):
    def test_arvore_real_verde(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS check-rodin-charger-doc", r.stdout)

    def _copia_minima(self, td):
        mod = load_checker()
        for rel in mod.REQUIRED_FILES:
            dst = pathlib.Path(td) / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        return pathlib.Path(td)

    def test_mutante_doc_sem_ref_vermelho(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._copia_minima(td)
            self.assertEqual(run(root).returncode, 0)
            doc = root / "docs/subsystems/charger.md"
            doc.write_text(doc.read_text().replace(
                "drivers/power/supply/mt6363-charger-rodin.c", "REMOVIDO"))
            r = run(root)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn("FAIL", r.stdout)

    def test_mutante_flip_status_vermelho(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._copia_minima(td)
            dtsi = root / ("arch/arm64/boot/dts/mediatek/"
                           "mt6899-charger-battery.dtsi")
            dtsi.write_text(dtsi.read_text().replace(
                'status = "disabled"', 'status = "okay"', 1))
            self.assertNotEqual(run(root).returncode, 0)

    def _mutante(self, rel, old, new):
        with tempfile.TemporaryDirectory() as td:
            root = self._copia_minima(td)
            self.assertEqual(run(root).returncode, 0)
            p = root / rel
            self.assertIn(old, p.read_text())
            p.write_text(p.read_text().replace(old, new, 1))
            self.assertNotEqual(run(root).returncode, 0)

    def test_mutantes_fixup_vermelhos(self):
        # linha canonica do checker compartilhado removida
        self._mutante("docs/subsystems/charger.md",
                      "compatible: `mediatek,mt6375-chg`", "REMOVIDO")
        # registro devm_ e .set_property = sao atuacao
        drv = "drivers/power/supply/mt6363-charger-rodin.c"
        self._mutante(drv, "-ENODEV",
                      "-ENODEV; devm_power_supply_register(x, y, z)")
        self._mutante(drv, "-ENODEV", "-ENODEV; .set_property = foo")
        # fragmento onda5 ligando charger
        self._mutante("arch/arm64/configs/rodin-73-charger-onda5.config",
                      "# CONFIG_CHARGER_MANAGER is not set",
                      "CONFIG_CHARGER_MANAGER=y")

    def test_mutantes_limite_carga_sem_prova_hw_vermelhos(self):
        # limite/policy em no disabled sem prova HW (HW=0) e
        # MT6368 inventado como charger: fail-closed
        dtsi = ("arch/arm64/boot/dts/mediatek/"
                "mt6899-charger-battery.dtsi")
        anc = 'compatible = "mediatek,mt6375-chg";'
        for ins in ("constant-charge-current-max-microamp = <3000000>;",
                    "monitored-battery = <&fuel_gauge>;",
                    'compatible = "mediatek,mt6368-charger";'):
            self._mutante(dtsi, anc, anc + "\n\t\t\t" + ins)
        # mesmo limite nos outros DTS do gate e props padrao
        # trickle/restart tambem reprovam (sem prefixo rodin,)
        self._mutante(dtsi, anc, anc + "\n\t\t\t"
                      "trickle-charge-current-microamp = <100000>;")
        self._mutante(dtsi, anc, anc + "\n\t\t\t"
                      "charge-restart-voltage-microvolt = <4100000>;")
        onda = ("arch/arm64/boot/dts/mediatek/"
                "mt6899-rodin-charger-onda5.dtsi")
        oanc = 'compatible = "rodin,charger-onda5-disabled";'
        self._mutante(onda, oanc, oanc + "\n\t\t"
                      "constant-charge-current-max-microamp = <3000000>;")
        m63 = ("arch/arm64/boot/dts/mediatek/"
               "mt6899-mt6363.dtsi")
        manc = 'compatible = "mediatek,mt6363";'
        self._mutante(m63, manc, manc + "\n\t\t"
                      "monitored-battery = <&fuel_gauge>;")

    def test_mutante_no_sem_status_vermelho(self):
        # status do vizinho nao cobre: no sem status proprio
        with tempfile.TemporaryDirectory() as td:
            root = self._copia_minima(td)
            dtsi = root / ("arch/arm64/boot/dts/mediatek/"
                           "mt6899-charger-battery.dtsi")
            dtsi.write_text(dtsi.read_text().replace(
                '\t\t\tcompatible = "mediatek,mt6375-chg";\n'
                '\t\t\tstatus = "disabled";',
                '\t\t\tcompatible = "mediatek,mt6375-chg";', 1))
            self.assertNotEqual(run(root).returncode, 0)

    def test_mutante_binding_sem_required_status_vermelho(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._copia_minima(td)
            bind = root / ("Documentation/devicetree/bindings/power/"
                           "supply/mediatek,mt6363-charger.yaml")
            bind.write_text(bind.read_text().replace(
                "required:\n  - compatible\n  - status\n",
                "required:\n  - compatible\n", 1))
            self.assertNotEqual(run(root).returncode, 0)

    def test_doc_linhas_canonicas_compartilhadas(self):
        # checker compartilhado exige o formato label: `ref`
        doc = (ROOT / "docs/subsystems/charger.md").read_text()
        for linha in ("- compatible: `mediatek,mt6375-chg`",
                      "- defconfig: `CONFIG_MFD_MT6375_RODIN=m`",
                      "- teste: `tests/test_mt6375_rodin_charger.py`"):
            self.assertIn(linha, doc)


    def test_mutante_flip_defconfig_vermelho(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._copia_minima(td)
            cfg = root / "arch/arm64/configs/rodin_defconfig"
            cfg.write_text(cfg.read_text().replace(
                "# CONFIG_CHARGER_MT6363_RODIN is not set",
                "CONFIG_CHARGER_MT6363_RODIN=y"))
            self.assertNotEqual(run(root).returncode, 0)

if __name__ == "__main__":
    unittest.main()
