"""Vigia-1833 lane9: dma-buf heaps ON pinado, ION legado proibido.

NAO-FLASHABLE, HW=0. UDMABUF=y/DMABUF_HEAPS=y/DMABUF_HEAPS_SYSTEM=m
existiam nos dois configs completos sem checker do lado ON; drop
silencioso do heap system nao tinha gate. CONFIG_ION* nao existe na
arvore (ION removido do upstream) e nao pode ressuscitar via vendor.
1 positivo + 7 mutacoes contra o checker real em root sintetico
copiado dos configs reais. Anti-Skipped: ausencia = FAIL.
Destino no repo: tests/test_73_real_dmabuf_ion_vigia1833.py
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
CHECKER = ROOT / "scripts/check-rodin-dmabuf-ion.py"
FULL = ("rodin_defconfig", "seed-off.config")


class TestDmabufIonVigia1833(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert CHECKER.is_file(), "checker ausente"
        for name in FULL:
            assert (CFG / name).is_file(), f"config ausente: {name}"

    def run_checker(self, mutate=None):
        with tempfile.TemporaryDirectory() as td:
            dst = pathlib.Path(td) / "arch/arm64/configs"
            dst.mkdir(parents=True)
            for src in CFG.glob("*.config"):
                shutil.copy(src, dst / src.name)
            for name in FULL:
                shutil.copy(CFG / name, dst / name)
            if mutate:
                mutate(dst)
            r = subprocess.run(
                [sys.executable, str(CHECKER), "--root", td],
                capture_output=True, text=True, timeout=30)
            return r.returncode, r.stdout + r.stderr

    @staticmethod
    def edit(dst, name, old, new):
        p = dst / name
        text = p.read_text()
        assert old in text, f"{name}: {old!r} ausente"
        p.write_text(text.replace(old, new, 1))

    def test_positivo_estado_real(self):
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)
        self.assertIn("OK dmabuf-ion", out)

    def test_mut_drop_heap_system(self):
        rc, out = self.run_checker(lambda d: self.edit(
            d, "rodin_defconfig", "CONFIG_DMABUF_HEAPS_SYSTEM=m\n", ""))
        self.assertEqual(rc, 1, out)
        self.assertIn("DMABUF_HEAPS_SYSTEM", out)

    def test_mut_heap_system_y(self):
        rc, out = self.run_checker(lambda d: self.edit(
            d, "seed-off.config", "CONFIG_DMABUF_HEAPS_SYSTEM=m",
            "CONFIG_DMABUF_HEAPS_SYSTEM=y"))
        self.assertEqual(rc, 1, out)

    def test_mut_heap_cma_on(self):
        rc, out = self.run_checker(lambda d: self.edit(
            d, "rodin_defconfig", "# CONFIG_DMABUF_HEAPS_CMA is not set",
            "CONFIG_DMABUF_HEAPS_CMA=y"))
        self.assertEqual(rc, 1, out)

    def test_mut_tee_heap_on(self):
        rc, out = self.run_checker(lambda d: self.edit(
            d, "rodin_defconfig", "# CONFIG_TEE_DMABUF_HEAPS is not set",
            "CONFIG_TEE_DMABUF_HEAPS=y"))
        self.assertEqual(rc, 1, out)

    def test_mut_ion_legado_ressuscita(self):
        def mut(d):
            p = d / "rodin_defconfig"
            p.write_text(p.read_text() + "CONFIG_ION=y\n")
        rc, out = self.run_checker(mut)
        self.assertEqual(rc, 1, out)
        self.assertIn("ION legado", out)

    def test_mut_udmabuf_off(self):
        rc, out = self.run_checker(lambda d: self.edit(
            d, "seed-off.config", "CONFIG_UDMABUF=y",
            "# CONFIG_UDMABUF is not set"))
        self.assertEqual(rc, 1, out)

    def test_mut_heap_extra(self):
        def mut(d):
            p = d / "seed-off.config"
            p.write_text(p.read_text()
                         + "CONFIG_DMABUF_HEAPS_VENDOR_X=y\n")
        rc, out = self.run_checker(mut)
        self.assertEqual(rc, 1, out)
        self.assertIn("heap extra", out)


if __name__ == "__main__":
    unittest.main()
