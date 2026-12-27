#!/usr/bin/env python3
"""Testes da lane prox-0015-lane02-gpu (Panthor objeto fail-closed)."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/prox0015-lane02-gpu"
sys.path.insert(0, str(LAB))
from check_panthor_objeto import validate  # noqa: E402

BASE = json.loads((LAB / "panthor_objeto.json").read_text(encoding="utf-8"))


def mut(fn):
    d = copy.deepcopy(BASE)
    fn(d)
    return d


class TestPanthorObjeto(unittest.TestCase):
    def test_manifest_honesto_passa(self):
        self.assertEqual(validate(BASE), [])

    def test_fixtures(self):
        for fx in sorted((LAB / "fixtures").glob("*.json")):
            erros = validate(json.loads(fx.read_text(encoding="utf-8")))
            if fx.name.startswith("pass_"):
                self.assertEqual(erros, [], fx.name)
            else:
                self.assertTrue(erros, f"{fx.name} devia reprovar")

    def test_mutacoes_reprovam(self):
        casos = {
            "compile_pass": lambda d: d["gates"].update(compile_o="PASS"),
            "objeto_compilado": lambda d: d["objeto"]["objetos_esperados_a_confirmar"][0].update(estado="COMPILADO"),
            "sha_inventado": lambda d: d["objeto"]["objeto_composto"].update(sha256="0" * 64),
            "tamanho_inventado": lambda d: d["objeto"]["objetos_esperados_a_confirmar"][1].update(tamanho_bytes=12345),
            "kconfig_y": lambda d: d["objeto"].update(kconfig_estado="y"),
            "compatible_chutado": lambda d: d["binding"].update(compatible_mt6899="mediatek,mt6899-mali"),
            "compatible_generico": lambda d: d["binding"].update(compatible_mt6899="arm,mali-valhall-csf"),
            "firmware_nomeado": lambda d: d["firmware_csf"].update(nome="mali_csffw.bin"),
            "firmware_carregado": lambda d: d["firmware_csf"].update(carregado=True),
            "probe_ok": lambda d: d["probe"].update(estado="PASS", reivindicavel=True),
            "render": lambda d: d["probe"].update(render_reivindicavel=True),
            "gpu_okay": lambda d: d.update(gpu_status="okay"),
            "flashable": lambda d: d.update(flashable=True),
            "hw_tocado": lambda d: d.update(hw_touched=True),
            "panvk_transfere": lambda d: d.update(panvk_66_transfers=True),
            "placar_inflado": lambda d: d["placar"].update(atual=154),
            "hw_inflado": lambda d: d["placar"].update(hw=1),
            "bool_como_int": lambda d: d.update(flashable=0),
            "chave_extra": lambda d: d.update(render_fps=60),
            "objeto_removido": lambda d: d["objeto"]["objetos_esperados_a_confirmar"].pop(),
            "barra_baixada": lambda d: d.update(fechamento_exige=["compile .o real"]),
            "qemu_prova": lambda d: d["gates"].update(qemu="PASS"),
        }
        for nome, fn in casos.items():
            with self.subTest(nome=nome):
                self.assertTrue(validate(mut(fn)), nome)

    def test_cli_pass_e_fail(self):
        ok = subprocess.run([sys.executable, str(LAB / "check_panthor_objeto.py")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("PASS", ok.stdout)
        fail_fx = LAB / "fixtures/fail_compile_pass.json"
        bad = subprocess.run([sys.executable, str(LAB / "check_panthor_objeto.py"),
                              str(fail_fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("FAIL", bad.stdout)

    def test_sem_claim_textual(self):
        doc = (ROOT / "docs/swarm/prox0015-lane02-gpu.md").read_text(encoding="utf-8")
        for termo in ("NAO-FLASHABLE", "HW=0", "153/190", "disabled",
                      "NAO-RODADO", "nao transfere"):
            self.assertIn(termo, doc)


if __name__ == "__main__":
    unittest.main()
