"""Lane1920: CMA/DMA_CMA off fail-closed (completa lane1904).

NAO-FLASHABLE, HW=0. CMA/DMA_CMA eram orfaos (ausentes) no
rodin_defconfig e no seed-off.config; so CMA_DEBUGFS, ZONE_DMA e
DMABUF_HEAPS_CMA estavam pinados off, e os fragmentos ja pinavam
CMA/DMA_CMA. Ausencia nao e pin: default/select do Kconfig poderia
ressuscitar CMA sem diff de config. 1 positivo + 7 mutacoes, todas
contra o checker real em root sintetico copiado dos configs reais.
Anti-Skipped: nenhum skip; arquivo/checker ausente = FAIL.
Destino no repo: tests/test_73_real_dma_cma_lane1920.py
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
CHECKER = ROOT / "scripts/check-rodin-dma-cma-disabled.py"
SYMBOLS = ("CMA", "DMA_CMA", "DMABUF_HEAPS_CMA", "ZONE_DMA")
FULL = ("rodin_defconfig", "seed-off.config")
FRAGMENTS = ("rodin-73-power-failclosed.config",
             "rodin-73-reserved-memory.config")


class TestDmaCmaLane1920(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Sem skip: ausencia e FAIL, nao Skipped.
        assert CHECKER.is_file(), "checker ausente"
        for name in FULL + FRAGMENTS:
            assert (CFG / name).is_file(), f"config ausente: {name}"

    def run_checker(self, mutate=None):
        """Copia configs reais p/ root sintetico, muta, roda checker."""
        with tempfile.TemporaryDirectory() as td:
            dst = pathlib.Path(td) / "arch/arm64/configs"
            dst.mkdir(parents=True)
            for src in CFG.glob("*.config"):
                shutil.copy(src, dst / src.name)
            for name in FULL:
                shutil.copy(CFG / name, dst / name)
            # Lote 0441: checker exige chamada exata 1x no
            # mini-build.sh (anti-orfao); fixture copia o real.
            mini = pathlib.Path(td) / "scripts/ci"
            mini.mkdir(parents=True)
            shutil.copy(ROOT / "scripts/ci/mini-build.sh",
                        mini / "mini-build.sh")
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

    def test_positivo_pin_exato_e_intactos(self):
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)
        defc = (CFG / "rodin_defconfig").read_text()
        # Heap system segue vivo; so o heap CMA fica off.
        self.assertIn("CONFIG_DMABUF_HEAPS=y", defc)
        self.assertIn("CONFIG_DMABUF_HEAPS_SYSTEM=m", defc)
        for name in FULL:
            text = (CFG / name).read_text()
            for sym in SYMBOLS:
                self.assertEqual(
                    text.count(f"# CONFIG_{sym} is not set"), 1,
                    f"{name} {sym}")

    def test_7_mutacoes_reprovam(self):
        off = "# CONFIG_{} is not set"
        cases = [
            # Ressurreicao nos configs completos.
            ("cma_y", lambda d: self.edit(
                d, "rodin_defconfig", off.format("CMA"),
                "CONFIG_CMA=y")),
            ("dma_cma_y", lambda d: self.edit(
                d, "seed-off.config", off.format("DMA_CMA"),
                "CONFIG_DMA_CMA=y")),
            ("heaps_cma_m", lambda d: self.edit(
                d, "rodin_defconfig", off.format("DMABUF_HEAPS_CMA"),
                "CONFIG_DMABUF_HEAPS_CMA=m")),
            ("zone_dma_y", lambda d: self.edit(
                d, "rodin_defconfig", off.format("ZONE_DMA"),
                "CONFIG_ZONE_DMA=y")),
            # Orfao: remover o pin (o furo original da lane1904).
            ("cma_removido", lambda d: self.edit(
                d, "rodin_defconfig", off.format("CMA") + "\n", "")),
            ("dma_cma_removido_seed", lambda d: self.edit(
                d, "seed-off.config", off.format("DMA_CMA") + "\n", "")),
            # Duplicado contraditorio apos o pin off.
            ("cma_duplicado_y", lambda d: self.edit(
                d, "rodin_defconfig", off.format("CMA"),
                off.format("CMA") + "\nCONFIG_CMA=y")),
        ]
        self.assertEqual(len(cases), 7)
        for label, mutate in cases:
            with self.subTest(mutacao=label):
                rc, out = self.run_checker(mutate)
                self.assertEqual(rc, 1, f"{label}: {out}")


if __name__ == "__main__":
    unittest.main()
