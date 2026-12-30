"""Gate vibrator/haptics rodin: ausencia AW86927 travada, HW=0.

NAO-FLASHABLE. O checker tem que estar chamado no mini-build
(antes do fetch) e reprovar mutacao: flip okay, status removido,
no AW86927 okay sem provider I2C/regulator, no AW86927 disabled
(gate de ausencia), pwms inventado, gpios puro, fallback extra,
filho extra sem status, prop generica, filho hall, driver
religado, pin apagado,
fragmento divergente, allowlist religada, binding-gate
duplicado recriado e warning mascarado na allowlist.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-haptics-vibrator.py"
MINI = ROOT / "scripts/ci/mini-build.sh"
FILES = (
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-input-haptics.config",
    "arch/arm64/boot/dts/mediatek/mt6899-input-haptics.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "scripts/ci/dt-binding-expected.txt",
    "scripts/ci/dt-binding-warnings-allowed.txt",
    "scripts/ci/resolved-config-allowlist.txt",
)
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-input-haptics.dtsi"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED = "arch/arm64/configs/seed-off.config"
FRAGMENT = "arch/arm64/configs/rodin-73-input-haptics.config"
ALLOWLIST = "scripts/ci/resolved-config-allowlist.txt"
EXPECTED = "scripts/ci/dt-binding-expected.txt"
WARNINGS = "scripts/ci/dt-binding-warnings-allowed.txt"
BINDING = ("Documentation/devicetree/bindings/input/"
           "awinic,aw86927-rodin-gate.yaml")


def run(root):
    return subprocess.run(
        [sys.executable, "-B", str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class TestHapticsVibrator(unittest.TestCase):
    def fixture(self, mutate=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        for rel in FILES:
            text = (ROOT / rel).read_text()
            if mutate and rel in mutate:
                text = mutate[rel](text)
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return root

    def test_repo_passa(self):
        self.assertEqual(run(ROOT).returncode, 0)

    def test_mini_build_chama_antes_do_fetch(self):
        text = MINI.read_text()
        call = 'python3 "$ROOT/scripts/check-rodin-haptics-vibrator.py"'
        self.assertEqual(text.count(call), 1)
        self.assertLess(text.index(call), text.index("fetch -q"))
        line = [ln for ln in text.splitlines() if call in ln][0]
        self.assertNotIn("||", line)

    def test_mutacoes_dts_reprovam(self):
        cases = [
            # flip okay do pwm-vibrator sem provider PWM provado
            lambda t: t.replace(
                'compatible = "pwm-vibrator";\n\t\tstatus = "disabled";',
                'compatible = "pwm-vibrator";\n\t\tstatus = "okay";'),
            # sem status o OF habilita: tambem reprova
            lambda t: t.replace(
                '\t\tcompatible = "pwm-vibrator";\n'
                '\t\tstatus = "disabled";\n',
                '\t\tcompatible = "pwm-vibrator";\n'),
            # AW86927 okay sem provider I2C/regulator: o caso central
            lambda t: t + '\n&i2c0 {\n\thaptics@5a {\n'
                          '\t\tcompatible = "awinic,aw86927";\n'
                          '\t\treg = <0x5a>;\n\t\tstatus = "okay";\n'
                          '\t};\n};\n',
            # AW86927 disabled tambem fura o gate de ausencia
            lambda t: t.replace(
                '};\n', '\trodin_aw86927: vibrator-aw86927 {\n'
                        '\t\tcompatible = "awinic,aw86927";\n'
                        '\t\tstatus = "disabled";\n\t};\n};\n', 1),
            # pwms inventado no no disabled
            lambda t: t.replace(
                'compatible = "pwm-vibrator";',
                'compatible = "pwm-vibrator";\n'
                '\t\tpwms = <&pwm 0 1000>;'),
            # supply inventado
            lambda t: t.replace(
                'compatible = "pwm-vibrator";',
                'compatible = "pwm-vibrator";\n'
                '\t\tvcc-supply = <&mt6368_vibrator>;'),
            # gpios puro (sem prefixo): regex ARMING nao pegava
            lambda t: t.replace(
                'compatible = "pwm-vibrator";',
                'compatible = "pwm-vibrator";\n'
                '\t\tgpios = <&pio 1 0>;'),
            # fallback extra no compatible
            lambda t: t.replace(
                'compatible = "pwm-vibrator";',
                'compatible = "pwm-vibrator", "foo,bar";'),
            # filho extra sem status dentro do vibrator
            lambda t: t.replace(
                '\t\tstatus = "disabled";\n\t};\n};',
                '\t\tstatus = "disabled";\n\t\textra {\n'
                '\t\t\tlinux,code = <1>;\n\t\t};\n\t};\n};'),
            # prop generica extra no gpio-keys
            lambda t: t.replace(
                'compatible = "gpio-keys";',
                'compatible = "gpio-keys";\n'
                '\t\tdebounce-interval = <10>;\n'
                '\t\twakeup-source;'),
            # filho tipo hall no gpio-keys, sem gpios
            lambda t: t.replace(
                'compatible = "gpio-keys";\n'
                '\t\tstatus = "disabled";',
                'compatible = "gpio-keys";\n'
                '\t\tstatus = "disabled";\n'
                '\t\tkey {\n\t\t\tlinux,input-type = <5>;\n'
                '\t\t\tlinux,code = <0>;\n\t\t};'),
        ]
        for i, mut in enumerate(cases):
            self.assertNotEqual(
                run(self.fixture({DTSI: mut})).returncode, 0, i)

    def test_mutacoes_config_reprovam(self):
        cases = [
            {DEFCONFIG: lambda t: t.replace(
                "# CONFIG_INPUT_AW86927 is not set",
                "CONFIG_INPUT_AW86927=m")},
            {DEFCONFIG: lambda t: t.replace(
                "# CONFIG_INPUT_PWM_VIBRA is not set\n", "")},
            {SEED: lambda t: t.replace(
                "# CONFIG_INPUT_AW86927 is not set",
                "CONFIG_INPUT_AW86927=y")},
            {FRAGMENT: lambda t: t.replace(
                "# CONFIG_INPUT_AW86927 is not set",
                "CONFIG_INPUT_AW86927=m")},
            {ALLOWLIST: lambda t: t + "CONFIG_INPUT_AW86927=m\n"},
            {EXPECTED: lambda t: t +
                "input/awinic,aw86927-rodin-gate.yaml\n"},
            {WARNINGS: lambda t: t + 'Warning: Duplicate '
                'compatible "awinic,aw86927" found in schemas '
                'matching "$id":\n'},
        ]
        for i, mut in enumerate(cases):
            self.assertNotEqual(
                run(self.fixture(mut)).returncode, 0, i)

    def test_binding_gate_recriado_reprova(self):
        root = self.fixture()
        path = root / BINDING
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("compatible:\n  const: awinic,aw86927\n")
        self.assertNotEqual(run(root).returncode, 0)


if __name__ == "__main__":
    unittest.main()
