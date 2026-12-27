#!/usr/bin/env python3
"""Robustez host: checkers fail-closed contra entrada malformada.

Auditoria noite-0556/05 sobre 3 checkers de scripts/ que falhavam
ABERTO (exit 0) ou com traceback diante de entrada vazia/truncada/
malformada/nao-UTF8:

  - check-defconfig-fonte-unica.py: defconfig vazio/truncado (0-2
    simbolos), fragmento vazio e valor malformado passavam; binario
    gerava traceback UnicodeDecodeError.
  - check-patch-series.py: series vazia com tudo em quarentena,
    patch vazio e SHA256SUMS com linha lixo/duplicada passavam;
    series nao-UTF8 gerava traceback.
  - check-series-sha256-manifesto.py: patch vazio com hash "certo",
    renumeracao.tsv com coluna extra e flag desconhecida passavam;
    entrada nao-UTF8 gerava traceback.

Contrato provado aqui: integro PASSA (rc 0); cada malformado sai
nonzero com FAIL/ERRO claro e SEM traceback. NAO-FLASHABLE, HW=0.
"""
import hashlib
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PATCH_OK = ("From: x\nSubject: [PATCH 1/1] a\n"
            "Signed-off-by: Fixture <f@example.invalid>\n\n---\n"
            # caca5-07: patch valido tem diff+hunk (vazio reprova)
            "diff --git a/drivers/misc/rodin-fixture.c "
            "b/drivers/misc/rodin-fixture.c\n"
            "--- a/drivers/misc/rodin-fixture.c\n"
            "+++ b/drivers/misc/rodin-fixture.c\n"
            "@@ -1 +1 @@\n-x\n+y\n")


def roda(script, *args):
    r = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts" / script), *args],
        capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


class MalformadaTest(unittest.TestCase):
    def assertFailClaro(self, rc, out):
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn("Traceback", out)
        self.assertTrue("FAIL" in out or "ERRO" in out, out)

    # --- check-defconfig-fonte-unica.py ---
    def defconfig_tree(self, td, defconfig=None, frags=10):
        cfg = pathlib.Path(td) / "arch/arm64/configs"
        cfg.mkdir(parents=True)
        if defconfig is None:
            linhas = ["CONFIG_ARCH_MEDIATEK=y"] + [
                f"CONFIG_RODIN_TEST_{i:04d}=y" for i in range(1005)]
            defconfig = "\n".join(linhas) + "\n"
        (cfg / "rodin_defconfig").write_text(defconfig)
        for i in range(frags):
            (cfg / f"rodin-73-f{i}.config").write_text(
                f"CONFIG_RODIN_FRAG_{i}=y\n")
        # caca6/07: baseline exato so-no-fragmento; fixture integra
        # espelha o baseline real e consolida RODIN_FRAG no defconfig.
        with open(cfg / "rodin_defconfig", "a") as fh:
            for i in range(frags):
                fh.write(f"CONFIG_RODIN_FRAG_{i}=y\n")
        (cfg / "rodin-73-connsys.config").write_text(
            "# CONFIG_WLAN is not set\n")
        (cfg / "rodin-73-modem-ccci-skeleton.config").write_text(
            "# CONFIG_MTK_CCCI_MT6899 is not set\n")
        (cfg / "rodin-73-display-touch.config").write_text(
            "# CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH is not set\n")
        (cfg / "rodin-73-touch-dual.config").write_text(
            "# CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH is not set\n")
        return cfg

    def test_defconfig_integro_passa(self):
        with tempfile.TemporaryDirectory() as td:
            self.defconfig_tree(td)
            rc, out = roda("check-defconfig-fonte-unica.py",
                           "--root", td)
            self.assertEqual(rc, 0, out)

    def test_defconfig_vazio_truncado_e_valor_malformado_falham(self):
        for nome, texto in (
                ("vazio", ""),
                ("truncado", "CONFIG_ARCH_MEDIATEK=y\nCONFIG_INPUT=y\n"),
                ("sem-ancora", "\n".join(
                    f"CONFIG_RODIN_TEST_{i:04d}=y"
                    for i in range(1005)) + "\n"),
                ("valor-lixo", None),
                ("string-aberta", None)):
            with self.subTest(nome=nome), \
                    tempfile.TemporaryDirectory() as td:
                if nome == "valor-lixo":
                    cfg = self.defconfig_tree(td)
                    with open(cfg / "rodin_defconfig", "a") as fh:
                        fh.write("CONFIG_QUEBRADO=y lixo solto\n")
                elif nome == "string-aberta":
                    cfg = self.defconfig_tree(td)
                    with open(cfg / "rodin_defconfig", "a") as fh:
                        fh.write('CONFIG_STRING="sem fechar\n')
                else:
                    self.defconfig_tree(td, defconfig=texto)
                rc, out = roda("check-defconfig-fonte-unica.py",
                               "--root", td)
                self.assertFailClaro(rc, out)

    def test_defconfig_fragmento_vazio_e_binario_falham(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = self.defconfig_tree(td)
            # 0 bytes = truncado; so-comentario documentado e legitimo
            # na arvore real (rodin-73-hw-ccf-voter.config).
            (cfg / "rodin-73-f0.config").write_text("")
            rc, out = roda("check-defconfig-fonte-unica.py",
                           "--root", td)
            self.assertFailClaro(rc, out)
        with tempfile.TemporaryDirectory() as td:
            cfg = self.defconfig_tree(td)
            (cfg / "rodin_defconfig").write_bytes(b"\xff\xfe\x00binario")
            rc, out = roda("check-defconfig-fonte-unica.py",
                           "--root", td)
            self.assertFailClaro(rc, out)

    # --- check-patch-series.py ---
    def series_tree(self, td, series="0001-a.patch\n",
                    patch=PATCH_OK, extra=None):
        d = pathlib.Path(td)
        (d / "0001-a.patch").write_text(patch)
        (d / "series").write_text(series)
        (d / "SERIES-BASE").write_text("0" * 40 + "\n")
        (d / "ALLOWED-PATHS.txt").write_text("drivers/misc/\n")
        n = len([ln for ln in series.splitlines() if ln.strip()])
        (d / "SERIES.md").write_text(
            f"# Série 0001–{n:04d}\n\n> **{n} patches** "
            f"(`series` com {n} linhas)\n")
        for nome, texto in (extra or {}).items():
            (d / nome).write_text(texto)
        return d

    def test_patch_series_integra_passa(self):
        with tempfile.TemporaryDirectory() as td:
            self.series_tree(td)
            rc, out = roda("check-patch-series.py", td)
            self.assertEqual(rc, 0, out)

    def test_patch_series_malformada_falha(self):
        vazio_hash = hashlib.sha256(b"").hexdigest()
        casos = (
            ("series-vazia-quarentena", dict(
                series="",
                extra={"QUARANTINE.txt": "0001-a.patch  # x\n"}), ()),
            ("quarentena-duplicada", dict(
                series="",
                extra={"QUARANTINE.txt":
                       "0001-a.patch  # x\n0001-a.patch  # y\n"}), ()),
            ("patch-vazio", dict(patch=""), ()),
            ("patch-sem-subject", dict(patch="From: x\n\n---\n"), ()),
            ("sha-lixo-e-duplicado", dict(
                patch="",
                extra={"SHA256SUMS":
                       f"linha lixo aqui\n{vazio_hash}  0001-a.patch\n"
                       f"{vazio_hash}  0001-a.patch\n"}),
             ("--require-sha",)),
        )
        for nome, kwargs, args in casos:
            with self.subTest(nome=nome), \
                    tempfile.TemporaryDirectory() as td:
                self.series_tree(td, **kwargs)
                rc, out = roda("check-patch-series.py", td, *args)
                self.assertFailClaro(rc, out)
        with tempfile.TemporaryDirectory() as td:
            d = self.series_tree(td)
            (d / "series").write_bytes(b"\xff\xfe0001-a.patch\n")
            rc, out = roda("check-patch-series.py", td)
            self.assertFailClaro(rc, out)

    # --- check-series-sha256-manifesto.py ---
    def manifesto_tree(self, td, patch=PATCH_OK, renum_extra="",
                       renum_header="antigo\tnovo\tsha256"):
        root = pathlib.Path(td)
        pdir = root / "patches" / "rodin"
        pdir.mkdir(parents=True)
        (root / "scripts").mkdir()
        digest = hashlib.sha256(patch.encode()).hexdigest()
        (pdir / "0001-a.patch").write_text(patch)
        (pdir / "series").write_text("0001-a.patch\n")
        (pdir / "SHA256SUMS").write_text(f"{digest}  0001-a.patch\n")
        (root / "scripts" / "manifesto-sha256.txt").write_text(
            f"{digest}  0001-a.patch\n")
        (root / "scripts" / "renumeracao.tsv").write_text(
            f"{renum_header}\n"
            f"0001-a.patch\t0001-a.patch\t{digest}{renum_extra}\n")
        return root

    def test_manifesto_integro_passa(self):
        with tempfile.TemporaryDirectory() as td:
            self.manifesto_tree(td)
            rc, out = roda("check-series-sha256-manifesto.py", td)
            self.assertEqual(rc, 0, out)

    def test_manifesto_malformado_falha(self):
        casos = (
            ("patch-vazio-hash-certo", dict(patch="")),
            ("patch-truncado-sem-diff",
             dict(patch="From: x\nSubject: [PATCH 1/1] a\n")),
            ("renum-coluna-extra", dict(renum_extra="\textra")),
            ("renum-header-errado",
             dict(renum_header="novo\tantigo\tsha256")),
        )
        for nome, kwargs in casos:
            with self.subTest(nome=nome), \
                    tempfile.TemporaryDirectory() as td:
                self.manifesto_tree(td, **kwargs)
                rc, out = roda("check-series-sha256-manifesto.py", td)
                self.assertFailClaro(rc, out)
        with tempfile.TemporaryDirectory() as td:
            root = self.manifesto_tree(td)
            rc, out = roda("check-series-sha256-manifesto.py", td,
                           "--flag-typo-inexistente")
            self.assertFailClaro(rc, out)
            (root / "patches" / "rodin" / "series").write_bytes(
                b"\xff\xfe0001-a.patch\n")
            rc, out = roda("check-series-sha256-manifesto.py", td)
            self.assertFailClaro(rc, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
