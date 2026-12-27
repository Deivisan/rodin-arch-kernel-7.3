#!/usr/bin/env python3
"""Testes negativos rapidos (sinteticos) dos checkers CI5. Timeout: <10s."""
import hashlib
import importlib.util
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(
        name.replace("-", "_"), ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


series = load("check-patch-series")


def write_patch(d, name, subject=None, corpo=None):
    # corpo unico por patch: serie valida nao repete diff (gate
    # reposicao-1412/07 reprova copia renumerada pelo fingerprint)
    stem = corpo or name.removesuffix(".patch")
    (d / name).write_text(
        f"From: x\nSubject: {subject or '[PATCH] x'}\n"
        "Signed-off-by: Fixture <f@example.invalid>\n\n---\n"
        # caca5-07: patch valido tem diff+hunk (vazio reprova no gate)
        f"diff --git a/drivers/misc/rodin-fixture-{stem}.c "
        f"b/drivers/misc/rodin-fixture-{stem}.c\n"
        f"--- a/drivers/misc/rodin-fixture-{stem}.c\n"
        f"+++ b/drivers/misc/rodin-fixture-{stem}.c\n"
        f"@@ -1 +1 @@\n-x-{stem}\n+y-{stem}\n", encoding="utf-8")


class SeriesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def base(self, n=3):
        names = [f"{i:04d}-p{i}.patch" for i in range(1, n + 1)]
        for name in names:
            write_patch(self.d, name)
        (self.d / "series").write_text("\n".join(names) + "\n")
        (self.d / "SERIES-BASE").write_text("0" * 40 + "\n")
        (self.d / "ALLOWED-PATHS.txt").write_text("drivers/misc/\n")
        (self.d / "SERIES.md").write_text(
            f"# Série 0001–{n:04d}\n\n> **{n} patches** "
            f"(`series` com {n} linhas)\n")
        return names

    def test_ok(self):
        self.base()
        self.assertEqual(series.check(self.d), [])

    def test_defeito_real_0123_duplicado_e_orfaos(self):
        # Replica cce2bc1 em miniatura: series ate 0003, dois 0004, 0005 orfao.
        self.base()
        write_patch(self.d, "0004-goodix.patch", "[PATCH 4/5] goodix")
        write_patch(self.d, "0004-pmdomain.patch")
        write_patch(self.d, "0005-pci.patch")
        errors = series.check(self.d)
        self.assertTrue(any("duplicado 0004" in e for e in errors), errors)
        self.assertTrue(any("sem quarentena" in e for e in errors), errors)

    def test_renumerado_com_quarentena_passa(self):
        self.base()
        write_patch(self.d, "0004-goodix.patch", "[PATCH 4/5] goodix")
        write_patch(self.d, "0005-pci.patch")
        write_patch(self.d, "0006-pmdomain.patch")  # era o 0004 duplicado
        (self.d / "QUARANTINE.txt").write_text(
            "0004-goodix.patch  # aguarda apply\n"
            "0005-pci.patch  # aguarda apply\n"
            "0006-pmdomain.patch  # header ausente no patch\n")
        self.assertEqual(series.check(self.d), [])

    def test_quarentena_intercalada_e_subject_errado(self):
        self.base()
        write_patch(self.d, "0004-x.patch", "[PATCH 9/9] x")
        (self.d / "QUARANTINE.txt").write_text("0002-p2.patch  # errado\n")
        errors = series.check(self.d)
        self.assertTrue(any("intercalada" in e for e in errors), errors)
        self.assertTrue(any("Subject" in e for e in errors), errors)

    def test_diff_duplicado_renumerado_reprova(self):
        # mesmo corpo de diff sob numero/Subject novos = copia
        self.base()
        write_patch(self.d, "0004-copia.patch", "[PATCH] copia",
                    corpo="0001-p1")
        (self.d / "QUARANTINE.txt").write_text(
            "0004-copia.patch  # copia renumerada\n")
        errors = series.check(self.d)
        self.assertTrue(any("diff duplicado" in e for e in errors),
                        errors)

    def test_sha(self):
        names = self.base()
        sums = []
        for name in names:
            digest = hashlib.sha256((self.d / name).read_bytes()).hexdigest()
            sums.append(f"{digest}  {name}")
        (self.d / "SHA256SUMS").write_text("\n".join(sums) + "\n")
        self.assertEqual(series.check(self.d, require_sha=True), [])
        write_patch(self.d, names[0], "[PATCH] adulterado")
        errors = series.check(self.d, require_sha=True)
        self.assertTrue(any("SHA256 diverge" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main(verbosity=2)
