"""Lane1835: keyboard/mouse/joystick estrangeiros fail-closed.

NAO-FLASHABLE, HW=0. O checker tem que estar chamado no mini-build
(antes do fetch) e reprovar mutacao: religar, apagar pin, pin so em
comentario, familia nova ligada, duplicado e no estrangeiro no DTS.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-input-ext-disabled.py"
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
DTS = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
MINI = ROOT / "scripts/ci/mini-build.sh"
OFF = ("KEYBOARD_CROS_EC", "MOUSE_ELAN_I2C", "INPUT_JOYSTICK",
       "JOYSTICK_XPAD", "SERIO_AMBAKMI")


def run(root):
    return subprocess.run(
        [sys.executable, "-B", str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class TestInputExtDisabled(unittest.TestCase):
    def fixture(self, defconfig=None, dts=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        for rel, text in (
                ("arch/arm64/configs/rodin_defconfig",
                 DEFCONFIG.read_text() if defconfig is None else defconfig),
                ("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                 DTS.read_text() if dts is None else dts)):
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return root

    def test_repo_passa_e_pins_exatos(self):
        self.assertEqual(run(ROOT).returncode, 0)
        lines = DEFCONFIG.read_text().splitlines()
        for sym in OFF:
            self.assertEqual(lines.count(f"# CONFIG_{sym} is not set"), 1)

    def test_mini_build_chama_antes_do_fetch(self):
        text = MINI.read_text()
        call = 'python3 "$ROOT/scripts/check-rodin-input-ext-disabled.py"'
        self.assertEqual(text.count(call), 1)
        self.assertLess(text.index(call), text.index("fetch -q"))
        line = [ln for ln in text.splitlines() if call in ln][0]
        self.assertNotIn("||", line)

    def test_mutacoes_reprovam(self):
        base = DEFCONFIG.read_text()
        for sym in OFF:  # religar qualquer um
            mut = base.replace(f"# CONFIG_{sym} is not set",
                               f"CONFIG_{sym}=y")
            self.assertNotEqual(run(self.fixture(mut)).returncode, 0, sym)
            mut = base.replace(f"# CONFIG_{sym} is not set\n", "")
            self.assertNotEqual(run(self.fixture(mut)).returncode, 0, sym)
        # pin falso so dentro de comentario nao conta como pin exato
        mut = base.replace("# CONFIG_JOYSTICK_XPAD is not set",
                           "# ver # CONFIG_JOYSTICK_XPAD is not set")
        self.assertNotEqual(run(self.fixture(mut)).returncode, 0)
        # familia nova estrangeira ligada reprova mesmo com pins ok
        for extra in ("CONFIG_KEYBOARD_ATKBD=y", "CONFIG_MOUSE_PS2=y",
                      "CONFIG_JOYSTICK_ANALOG=m"):
            self.assertNotEqual(
                run(self.fixture(base + extra + "\n")).returncode, 0, extra)
        # duplicado e no estrangeiro no DTS reprovam
        mut = base + "# CONFIG_MOUSE_ELAN_I2C is not set\n"
        self.assertNotEqual(run(self.fixture(mut)).returncode, 0)
        dts = DTS.read_text() + '\n/* x */ elan { compatible = "elan,x"; };\n'
        self.assertNotEqual(run(self.fixture(dts=dts)).returncode, 0)


if __name__ == "__main__":
    unittest.main()
