#!/usr/bin/env python3
"""GPU estrangeiro residual off fail-closed (rodin MT6899, HW=0).

A GPU do rodin e Mali Valhall (no gpu@13000000 disabled, sem
providers); Panthor/Panfrost sao a frente propria. Residual distinto:
o defconfig herdado ligava =m tres drivers de GPU de outro hardware
-- DRM_ETNAVIV (Vivante), DRM_LIMA (Mali-400) e DRM_NOUVEAU (NVIDIA)
-- que nunca fazem probe no MT6899. Nenhum gate pegava: o checker
roundtrip nao tinha esses prefixos em FOREIGN_PREFIXES (zero
finding), o checker gpu-mali so valida o no DTS, o perigoso nao
lista GPU e o mini-build exigia o =m sobreviver ao Kconfig.
Este teste roda no CI (glob tests/test_73_real_*.py do mini-build).
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
OFF = ("DRM_ETNAVIV", "DRM_LIMA", "DRM_NOUVEAU")
FAMILY = re.compile(
    r"^CONFIG_DRM_(ETNAVIV|LIMA|NOUVEAU)(_[A-Z0-9_]+)?=[ym]$")


def errors(text, label):
    """Pin exato ancorado 1x por simbolo; comentario nao conta."""
    errs = []
    lines = text.splitlines()
    for sym in OFF:
        pin = f"# CONFIG_{sym} is not set"
        if lines.count(pin) != 1:
            errs.append(f"{label}: pin off exato ausente/duplicado: {pin}")
    for line in lines:
        if FAMILY.match(line):
            errs.append(f"{label}: GPU estrangeiro ligado: {line}")
    return errs


class GpuEstrangeiro(unittest.TestCase):
    def read(self, rel):
        p = ROOT / rel
        self.assertTrue(p.is_file(), f"ausente: {rel}")
        return p.read_text()

    def test_defconfig_e_seed_off(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/seed-off.config"):
            self.assertEqual(errors(self.read(rel), rel), [])

    def test_fragmentos_sem_gpu_estrangeiro(self):
        frags = sorted((ROOT / "arch/arm64/configs").glob("rodin-73-*.config"))
        self.assertTrue(frags, "nenhum fragmento: varredura vazia = FAIL")
        for frag in frags:
            for line in frag.read_text().splitlines():
                self.assertIsNone(FAMILY.match(line), f"{frag.name}: {line}")

    def test_checker_cobre_prefixos_sem_debt(self):
        chk = self.read("scripts/check-rodin-defconfig-roundtrip.py")
        for token in ('"DRM_ETNAVIV"', '"DRM_LIMA"', '"DRM_NOUVEAU"'):
            self.assertIn(token, chk, f"checker sem cobertura {token}")
        for sym in OFF:
            self.assertNotIn(f"FOREIGN-DRIVER:{sym}=", chk,
                             "DEBT de GPU estrangeiro nao volta")

    def test_dts_sem_no_gpu_estrangeiro(self):
        dts = sorted((ROOT / "arch/arm64/boot/dts/mediatek").glob("mt6899*.dts*"))
        self.assertTrue(dts, "nenhum DTS: varredura vazia = FAIL")
        for f in dts:
            for line in f.read_text().splitlines():
                if "compatible" in line and "=" in line:
                    self.assertIsNone(
                        re.search(r"vivante|etnaviv|nvidia|nouveau", line, re.I),
                        f"{f.name}: no GPU estrangeiro: {line.strip()}")

    def test_mutacoes_falham(self):
        good = "\n".join(f"# CONFIG_{s} is not set" for s in OFF) + "\n"
        self.assertEqual(errors(good, "mut"), [])
        for bad in (good.replace("# CONFIG_DRM_ETNAVIV is not set",
                                 "CONFIG_DRM_ETNAVIV=m"),
                    good.replace("# CONFIG_DRM_LIMA is not set",
                                 "CONFIG_DRM_LIMA=y"),
                    good.replace("# CONFIG_DRM_NOUVEAU is not set",
                                 "CONFIG_DRM_NOUVEAU=m"),
                    # sub-simbolo da familia tambem reprova
                    good + "CONFIG_DRM_NOUVEAU_BACKLIGHT=m\n",
                    # pin falso em comentario nao satisfaz o pin exato
                    good.replace("# CONFIG_DRM_LIMA is not set",
                                 "# nota: CONFIG_DRM_LIMA is not set aqui"),
                    # duplicar pin tambem e FAIL (fonte ambigua)
                    good + "# CONFIG_DRM_LIMA is not set\n"):
            self.assertTrue(errors(bad, "mut"), f"mutacao passou: {bad!r}")


if __name__ == "__main__":
    unittest.main()
