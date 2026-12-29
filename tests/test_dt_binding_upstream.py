#!/usr/bin/env python3
"""dt-binding fase B: helpers fail-closed sem arvore kernel (leve).

Overlay colisao/conjunto, baseline ratchet nos dois sentidos,
warnings exatos, mutantes com ancora unica e requirements pinado.
O upstream real (make dt_binding_check/dtbs_check) roda no CI
job dtbs-upstream; aqui so a logica que nao pode mascarar.
"""
import datetime
import importlib.util
import pathlib
import re
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "up", ROOT / "scripts/ci/dt-binding-upstream.py")
up = importlib.util.module_from_spec(spec)
spec.loader.exec_module(up)


def make_root(tmp):
    """Root minimo: 1 binding + overlay fixo + 1 dtsi."""
    root = pathlib.Path(tmp) / "root"
    (root / up.BINDINGS / "clock").mkdir(parents=True)
    (root / up.BINDINGS / "clock/x.yaml").write_text("x: 1\n")
    (root / "scripts/ci").mkdir(parents=True)
    (root / up.EXPECTED).write_text("# lista\nclock/x.yaml\n")
    for rel in up.OVERLAY_FIXED:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("fixed\n")
    dts = root / up.DTS_DIR
    dts.mkdir(parents=True)
    (dts / "mt6899-rodin.dts").write_text("/dts-v1/;\n")
    tree = pathlib.Path(tmp) / "tree"
    (tree / up.DTS_DIR).mkdir(parents=True)
    (tree / up.DTS_DIR / "Makefile").write_text("# mk\n")
    return root, tree


class Overlay(unittest.TestCase):
    def test_overlay_ok_e_idempotente(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, tree = make_root(tmp)
            self.assertEqual(up.cmd_overlay(root, tree), 0)
            self.assertTrue((tree / up.BINDINGS / "clock/x.yaml").is_file())
            mk = (tree / up.DTS_DIR / "Makefile").read_text()
            self.assertEqual(mk.count(up.MAKEFILE_LINE), 1)
            # segunda vez: identico mantido, linha nao duplica
            self.assertEqual(up.cmd_overlay(root, tree), 0)
            mk = (tree / up.DTS_DIR / "Makefile").read_text()
            self.assertEqual(mk.count(up.MAKEFILE_LINE), 1)

    def test_colisao_diferente_falha(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, tree = make_root(tmp)
            dst = tree / up.BINDINGS / "clock/x.yaml"
            dst.parent.mkdir(parents=True)
            dst.write_text("upstream diferente\n")
            with self.assertRaises(ValueError) as ctx:
                up.cmd_overlay(root, tree)
            self.assertIn("colisao", str(ctx.exception))

    def test_conjunto_divergente_falha(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _tree = make_root(tmp)
            (root / up.BINDINGS / "clock/extra.yaml").write_text("y: 2\n")
            with self.assertRaises(ValueError):
                up.expected_bindings(root)


class BaselineWarnings(unittest.TestCase):
    def _write(self, tmp, name, text):
        p = pathlib.Path(tmp) / name
        p.write_text(text)
        return p

    def test_baseline_exata_e_ratchet(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = self._write(tmp, "base.txt",
                               "# expira: 2999-01-01\nviolacao A\n")
            log = self._write(tmp, "log.txt",
                              "/x/y.dtb: violacao A\n\tfrom schema $id: z\n")
            self.assertEqual(up.cmd_baseline(base, [log]), 0)
            novo = self._write(tmp, "novo.txt",
                               "/x/y.dtb: violacao A\n/x/y.dtb: violacao B\n")
            self.assertEqual(up.cmd_baseline(base, [novo]), 1)
            limpo = self._write(tmp, "limpo.txt", "")
            self.assertEqual(up.cmd_baseline(base, [limpo]), 1)

    def test_warnings_exatos(self):
        with tempfile.TemporaryDirectory() as tmp:
            allow = self._write(tmp, "allow.txt",
                                "# expira: 2999-01-01\n"
                                "Warning: conhecido\n")
            log = self._write(tmp, "log.txt",
                              "make stuff\nWarning: conhecido\n")
            self.assertEqual(up.cmd_warnings(log, allow), 0)
            log2 = self._write(tmp, "log2.txt", "Warning: novo\n")
            self.assertEqual(up.cmd_warnings(log2, allow), 1)

    def test_expira_obrigatoria_e_vencida(self):
        # caca4 08: prazo so em comentario livre nunca expirava;
        # violacao persistente passava verde apos o prazo.
        hoje = datetime.date(2026, 12, 27)
        with tempfile.TemporaryDirectory() as tmp:
            log = self._write(tmp, "log.txt", "Warning: conhecido\n")
            blog = self._write(tmp, "blog.txt", "/x/y.dtb: violacao A\n")
            vencida = self._write(
                tmp, "vencida.txt",
                "# expira: 2026-12-26\nWarning: conhecido\n")
            self.assertEqual(up.cmd_warnings(log, vencida, hoje), 1)
            base_vencida = self._write(
                tmp, "base_vencida.txt",
                "# expira: 2020-01-01\nviolacao A\n")
            self.assertEqual(
                up.cmd_baseline(base_vencida, [blog], hoje), 1)
            sem = self._write(tmp, "sem.txt",
                              "# Revisar ate 2020-01-01.\n"
                              "Warning: conhecido\n")
            self.assertEqual(up.cmd_warnings(log, sem, hoje), 1)
            dup = self._write(tmp, "dup.txt",
                              "# expira: 2999-01-01\n"
                              "# expira: 2999-01-01\n"
                              "Warning: conhecido\n")
            self.assertEqual(up.cmd_warnings(log, dup, hoje), 1)
            invalida = self._write(tmp, "invalida.txt",
                                   "# expira: 2027-13-01\n"
                                   "Warning: conhecido\n")
            self.assertEqual(up.cmd_warnings(log, invalida, hoje), 1)
            no_dia = self._write(tmp, "no_dia.txt",
                                 "# expira: 2026-12-27\n"
                                 "Warning: conhecido\n")
            self.assertEqual(up.cmd_warnings(log, no_dia, hoje), 0)


class MutantesRequirements(unittest.TestCase):
    def test_mutante_ancora_unica(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = pathlib.Path(tmp)
            dts = tree / up.DTS_DIR / "mt6899-rodin.dts"
            dts.parent.mkdir(parents=True)
            dts.write_text("/dts-v1/;\n")
            self.assertEqual(up.apply_mutant("prop-inventada", tree), 0)
            self.assertIn("rodin-mutant-prop", dts.read_text())
            with self.assertRaises(ValueError):
                up.apply_mutant("prop-inventada", tree)
            with self.assertRaises(ValueError):
                up.apply_mutant("nao-existe", tree)

    def test_requirements_pinado_com_hash(self):
        text = (ROOT / "scripts/ci/requirements-dtbs.txt").read_text()
        pkgs = re.findall(r"^([A-Za-z0-9_.-]+)==([^\s\\]+)", text, re.M)
        self.assertIn(("dtschema", "2026.12"), pkgs)
        self.assertIn(("yamllint", "1.37.1"), pkgs)
        body = "\n".join(ln for ln in text.splitlines()
                         if not ln.startswith("#"))
        self.assertNotIn(">=", body)
        self.assertNotIn("~=", body)
        for name, _ver in pkgs:
            block = text.split(f"{name}==", 1)[1]
            self.assertIn("--hash=sha256:", block.split("\n\n")[0]
                          if "\n\n" in block else block, name)

    def test_arvore_real_conjunto_e_baseline(self):
        rels = up.expected_bindings(ROOT)
        # 84 medido na arvore (disco == expected, sem duplicado):
        # 83 pos-lote B + 1 binding dma do manifesto 39 (3da0221).
        # 81 pos-lote A (80 pos-dedupe aw86927/syscon 27/12 + 1
        # power/mediatek,mt6899-suspend.yaml do lote A 0dcb26fb0)
        # + 2 legitimos do lote B (d71ceafc0, entraram no expected
        # no mesmo commit; o pin ficou defasado em 81):
        # input/touchscreen/goodix,gt9916r.yaml e
        # sound/mediatek,mt6899-mt6363-audio-rodin.yaml.
        # expected_bindings ja exige lista == disco, sem duplicado.
        self.assertEqual(len(rels), 84)
        for name in ("input/touchscreen/goodix,gt9916r.yaml",
                     "sound/mediatek,mt6899-mt6363-audio-rodin.yaml"):
            self.assertIn(name, rels)
        for name in ("dt-binding-baseline.txt",
                     "dt-binding-warnings-allowed.txt"):
            text = (ROOT / "scripts/ci" / name).read_text()
            self.assertIn("2027-01-31", text, name)


if __name__ == "__main__":
    unittest.main()
