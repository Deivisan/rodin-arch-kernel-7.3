"""Regulator estrangeiro fail-closed (lane1839, NAO-FLASHABLE, HW=0).

O checker de familia (check-rodin-defconfig-power.py) nao e chamado
pelo mini-build nem pelo workflow; o loop do mini-build so confere
linhas presentes no defconfig. Logo REGULATOR_* estrangeiro =y, pin
apagado + select, ou simbolo ausente ligando por default passavam.
A guarda vive no mini-build.sh sobre o .config resolvido; este teste
extrai o trecho real entre marcadores e o executa (nao copia a regex).
"""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MINI = ROOT / "scripts/ci/mini-build.sh"
CONFIGS = (
    ROOT / "arch/arm64/configs/rodin_defconfig",
    ROOT / "arch/arm64/configs/rodin-73-power-failclosed.config",
    ROOT / "arch/arm64/configs/seed-off.config",
)
FOREIGN = (
    "AXP20X", "BD718XX", "CROS_EC", "DA9211", "FAN53555",
    "HI6421V530", "LP873X", "MAX77620", "MP8859", "PCA9450",
    "PFUZE100", "QCOM_PM8008", "QCOM_SPMI", "QCOM_USB_VBUS",
    "RK808", "S2MPS11", "TPS65132", "TPS65219",
)


def guard_snippet():
    lines = MINI.read_text().splitlines()
    starts = [i for i, ln in enumerate(lines)
              if ln.startswith("# regulator-ext-l1839:")]
    ends = [i for i, ln in enumerate(lines)
            if ln.strip() == "# /regulator-ext-l1839"]
    assert len(starts) == 1 and len(ends) == 1, (starts, ends)
    assert starts[0] < ends[0]
    # Guarda depois do loop do defconfig, nao em comentario solto.
    assert 'test "$fail" -eq 0' in lines[:starts[0]]
    return "\n".join(lines[starts[0]:ends[0] + 1]) + "\n"


def run_guard(resolved):
    with tempfile.TemporaryDirectory() as td:
        out = pathlib.Path(td)
        (out / ".config").write_text(resolved)
        script = 'set -euo pipefail\nOUT="$1"\n' + guard_snippet()
        return subprocess.run(["bash", "-c", script, "guard", str(out)],
                              capture_output=True, text=True, timeout=30)


class TestRegulatorExt(unittest.TestCase):
    def test_pins_estrangeiros_exatos_nos_tres_arquivos(self):
        for path in CONFIGS:
            lines = path.read_text().splitlines()
            for sym in FOREIGN:
                self.assertIn(f"# CONFIG_REGULATOR_{sym} is not set",
                              lines, f"{path.name}:{sym}")
            ligado = [ln for ln in lines
                      if ln.startswith("CONFIG_REGULATOR_")
                      and ln.rsplit("=", 1)[-1] in ("y", "m")]
            self.assertEqual(ligado, [], path.name)

    def test_guarda_resolvido_limpo_passa(self):
        # Core sem sufixo e pin em comentario nao sao provider ligado.
        r = run_guard("CONFIG_REGULATOR=y\n"
                      "# CONFIG_REGULATOR_QCOM_SPMI is not set\n"
                      "# CONFIG_REGULATOR_FAN53555=y (comentario)\n")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_guarda_negativos_falham(self):
        for resolved in (
            "CONFIG_REGULATOR_FAN53555=y\n",      # estrangeiro =y
            "CONFIG_REGULATOR_QCOM_SPMI=m\n",     # pin apagado + select
            "CONFIG_REGULATOR_QCOM_RPMH=y\n",     # ausente do defconfig
            "CONFIG_REGULATOR_TPS65219=y\n",      # estrangeiro TI
        ):
            r = run_guard(resolved)
            self.assertNotEqual(r.returncode, 0, resolved)
            self.assertIn("FAIL regulator", r.stderr)


if __name__ == "__main__":
    unittest.main()
