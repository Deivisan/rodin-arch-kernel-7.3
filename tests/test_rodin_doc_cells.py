#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Teste do checker da dimensao doc (21 subsistemas), NAO-FLASHABLE.

Positivo: checker passa na arvore real e imprime 21/21.
Negativos fail-closed, numa fixture minima copiada da arvore real:
doc ausente, compatible divergente no doc, linha de defconfig
divergente no doc, teste referenciado ausente e checker orfao de CI
devem reprovar com rc != 0. Sem isso, doc viraria papel inutil.
"""

import importlib.util
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-doc-cells.py"


def run_checker(root):
    return subprocess.run(
        [sys.executable, "-B", str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=120)


class TestRodinDocCells(unittest.TestCase):
    def make_fixture(self, tmp):
        root = pathlib.Path(tmp)
        for rel in ("docs/subsystems", ".github/workflows",
                    "arch/arm64/configs", "arch/arm64/boot/dts/mediatek",
                    "scripts/ci", "tests"):
            (root / rel).mkdir(parents=True, exist_ok=True)
        for src in (ROOT / "docs/subsystems").glob("*.md"):
            shutil.copy2(src, root / "docs/subsystems" / src.name)
        for rel in (".github/workflows/ci-guardas.yml",
                    ".github/workflows/ci-testes-a.yml",
                    ".github/workflows/ci-testes-b.yml",
                    "scripts/ci/run-lane-tests.sh"):
            shutil.copy2(ROOT / rel, root / rel)
        shutil.copy2(ROOT / "arch/arm64/configs/rodin_defconfig",
                     root / "arch/arm64/configs/rodin_defconfig")
        for src in (ROOT / "arch/arm64/boot/dts/mediatek").iterdir():
            if src.suffix in (".dts", ".dtsi"):
                shutil.copy2(src, root / "arch/arm64/boot/dts/mediatek" / src.name)
        # So os arquivos referenciados pelos docs (nao a suite
        # inteira): teste canonico + refs EXTRA_REFS (driver/binding/
        # dt/fragmento/checker) citadas como "- label: `caminho`".
        for doc in (root / "docs/subsystems").glob("*.md"):
            refs = set(re.findall(r"`([^`\n]+)`", doc.read_text()))
            for rel in refs:
                if "/" in rel and " " not in rel and (ROOT / rel).is_file():
                    dst = root / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(ROOT / rel, dst)
        return root

    def test_checker_passes_on_real_tree(self):
        result = run_checker(ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("doc cells: 21/21 PASS", result.stdout)
        self.assertEqual(result.stdout.count("PASS doc "), 21)

    def test_fixture_positive(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_checker(self.make_fixture(tmp))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("21/21 PASS", result.stdout)

    def test_missing_doc_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            (root / "docs/subsystems/gpu.md").unlink()
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("gpu: doc ausente", result.stderr)

    def test_dangling_compatible_in_doc_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            doc = root / "docs/subsystems/gpu.md"
            doc.write_text(doc.read_text().replace(
                "mediatek,mt6899-mali", "mediatek,mt0000-inexistente"))
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("gpu:", result.stderr)

    def test_defconfig_flip_without_doc_update_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            cfg = root / "arch/arm64/configs/rodin_defconfig"
            cfg.write_text(cfg.read_text().replace(
                "CONFIG_DRM_PANTHOR=m", "# CONFIG_DRM_PANTHOR is not set"))
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("gpu:", result.stderr)

    def test_missing_referenced_test_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            (root / "tests/test_check_rodin_usb_disabled.py").unlink()
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("usb: teste ausente", result.stderr)

    def test_orphan_checker_outside_ci_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            wf = root / ".github/workflows/ci-guardas.yml"
            wf.write_text(wf.read_text().replace(
                "python3 scripts/check-rodin-doc-cells.py", "true"))
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("checker orfao", result.stderr)

    def test_sensores_missing_driver_ref_fails(self):
        # Mutante RED: ref real some da arvore -> doc nao prova celula.
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            (root / "drivers/iio/sensors/rodin-mt6899-sensors.c").unlink()
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("sensores: driver ausente", result.stderr)

    def test_sensores_broken_ref_in_doc_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            doc = root / "docs/subsystems/sensores.md"
            doc.write_text(doc.read_text().replace(
                "scripts/check-rodin-scp-sensorhub.py",
                "scripts/check-rodin-scp-sensorhub-sumiu.py"))
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("sensores:", result.stderr)

    def test_sensores_binding_anchor_drift_fails(self):
        # Arquivo existe mas ancora sumiu: existencia so nao basta.
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            binding = (root / "Documentation/devicetree/bindings/iio"
                       / "mediatek,mt6899-sensorhub.yaml")
            binding.write_text(binding.read_text().replace(
                "const: mediatek,mt6899-sensorhub",
                "const: mediatek,mt0000-outro"))
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("sensores: binding", result.stderr)

    def test_sensores_all_extra_ref_anchors_fail_when_swapped(self):
        # Todas as 7 ancoras EXTRA_REFS, nao so binding: trocar a
        # ancora no artefato (arquivo presente) tem de reprovar.
        spec = importlib.util.spec_from_file_location(
            "check_rodin_doc_cells", CHECKER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        refs = module.EXTRA_REFS["sensores"]
        self.assertEqual(len(refs), 7)
        for label, rel, anchor in refs:
            with self.subTest(label=label), \
                    tempfile.TemporaryDirectory() as tmp:
                root = self.make_fixture(tmp)
                ref = root / rel
                body = ref.read_text()
                self.assertIn(anchor, body)
                ref.write_text(body.replace(anchor, "ANCORA-TROCADA"))
                result = run_checker(root)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"sensores: {label}", result.stderr)


    def test_camera_missing_driver_ref_fails(self):
        # Mutante RED: ref real some da arvore -> doc nao prova celula.
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            (root / "drivers/media/platform/mediatek"
             / "mt6899-rodin-camera/rodin_camera.c").unlink()
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("camera: driver ausente", result.stderr)

    def test_camera_broken_ref_in_doc_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_fixture(tmp)
            doc = root / "docs/subsystems/camera.md"
            doc.write_text(doc.read_text().replace(
                "scripts/check-rodin-camera-disabled.py",
                "scripts/check-rodin-camera-sumiu.py"))
            result = run_checker(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("camera:", result.stderr)

    def test_camera_all_extra_ref_anchors_fail_when_swapped(self):
        # Todas as 7 ancoras EXTRA_REFS de camera: trocar a ancora
        # no artefato (arquivo presente) tem de reprovar.
        spec = importlib.util.spec_from_file_location(
            "check_rodin_doc_cells", CHECKER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        refs = module.EXTRA_REFS["camera"]
        self.assertEqual(len(refs), 7)
        for label, rel, anchor in refs:
            with self.subTest(label=label), \
                    tempfile.TemporaryDirectory() as tmp:
                root = self.make_fixture(tmp)
                ref = root / rel
                body = ref.read_text()
                self.assertIn(anchor, body)
                ref.write_text(body.replace(anchor, "ANCORA-TROCADA"))
                result = run_checker(root)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"camera: {label}", result.stderr)


if __name__ == "__main__":
    unittest.main()
