"""NVMe estrangeiro residual fora do rodin 7.3 (NAO-FLASHABLE, HW=0).

Rodin nao tem NVMe nem slot M.2: boot storage e UFS (disabled no DTS),
o host PCIe nem e incluido no mt6899-rodin.dts e mt6899-pcie.dtsi e
todo status="disabled". BLK_DEV_NVME/NVME_MULTIPATH/POWER_SEQUENCING_
PCIE_M2 ligados eram residuo do seed arm64: pin explicito off na fonte
(rodin_defconfig) e no espelho (seed-off.config), banidos no guard de
storage e conferidos aqui -- este arquivo roda no CI pelo glob
tests/test_73_real_*.py do mini-build.yml, e o mini-build.sh chama o
guard antes do fetch/build. Pin em comentario nao conta: so linha
ancorada exata, exatamente uma vez.
"""
import importlib.util
import pathlib
import re
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
PINS = ("BLK_DEV_NVME", "NVME_MULTIPATH", "POWER_SEQUENCING_PCIE_M2")
FAMILY_ON = re.compile(
    r"^CONFIG_(?:BLK_DEV_NVME|NVME_[A-Z0-9_]+|POWER_SEQUENCING_PCIE_M2)"
    r"=[ym]$", re.M)


def assert_pins_off(text, name):
    for sym in PINS:
        pin = f"# CONFIG_{sym} is not set"
        if text.splitlines().count(pin) != 1:
            raise AssertionError(f"{name}: pin exato unico ausente: {pin}")
    on = FAMILY_ON.findall(text)
    if on:
        raise AssertionError(f"{name}: NVMe/M.2 ligado: {on}")


def load_guard():
    path = ROOT / "scripts/check-rodin-storage-guard.py"
    spec = importlib.util.spec_from_file_location("storage_guard", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestNvmeExt(unittest.TestCase):
    def test_fonte_e_espelho_pinados_off(self):
        for name in ("rodin_defconfig", "seed-off.config"):
            assert_pins_off((CONFIGS / name).read_text(), name)

    def test_fragmentos_sem_nvme_ligado(self):
        frags = sorted(CONFIGS.glob("*.config"))
        self.assertTrue(frags, "sem fragmentos")
        for frag in frags:
            self.assertIsNone(FAMILY_ON.search(frag.read_text()),
                              f"{frag.name}: NVMe/M.2 ligado")

    def test_guard_bane_e_reprova_mutacao(self):
        guard = load_guard()
        for sym in PINS:
            self.assertIn(f"CONFIG_{sym}", guard.CONFIG_BAN)
        real = (CONFIGS / "rodin_defconfig").read_text()
        with tempfile.TemporaryDirectory() as td:
            cfg = pathlib.Path(td) / "rodin_defconfig"
            cfg.write_text(real)
            guard.check_defconfig(str(cfg), dts_proven=True)
            for sym in PINS:
                for val in ("y", "m"):
                    cfg.write_text(real.replace(
                        f"# CONFIG_{sym} is not set",
                        f"CONFIG_{sym}={val}"))
                    with self.assertRaises(guard.Fail):
                        guard.check_defconfig(str(cfg), dts_proven=True)

    def test_pin_em_comentario_ausencia_e_duplicado_falham(self):
        base = "\n".join(f"# CONFIG_{s} is not set" for s in PINS) + "\n"
        assert_pins_off(base, "base")
        for bad in (base.replace("# CONFIG_BLK_DEV_NVME is not set",
                                 "# ex: # CONFIG_BLK_DEV_NVME is not set"),
                    base.replace("# CONFIG_NVME_MULTIPATH is not set\n", ""),
                    base + "# CONFIG_BLK_DEV_NVME is not set\n",
                    base + "CONFIG_NVME_FABRICS=m\n"):
            with self.assertRaises(AssertionError):
                assert_pins_off(bad, "mutacao")

    def test_dts_sem_nvme_e_pcie_fora(self):
        dts = ROOT / "arch/arm64/boot/dts/mediatek"
        rodin = (dts / "mt6899-rodin.dts").read_text()
        self.assertNotIn("mt6899-pcie", rodin)
        self.assertIsNone(re.search(r"\bnvme\b", rodin, re.I))
        pcie = (dts / "mt6899-pcie.dtsi").read_text()
        self.assertNotIn('status = "okay"', pcie)

    def test_wiring_ci_e_mini_build(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-storage-guard.py", mini)
        self.assertIn("mt6899-storage.dtsi", mini)
        self.assertIn('--defconfig "$DEFCONFIG"', mini)
        wf = (ROOT / ".github/workflows/mini-build.yml").read_text()
        self.assertIn("tests/test_73_real_*.py", wf)


if __name__ == "__main__":
    unittest.main()
