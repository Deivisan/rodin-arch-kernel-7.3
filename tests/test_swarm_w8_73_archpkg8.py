#!/usr/bin/env python3
"""Testes w8-73-archpkg8 (ledger IgnorePkg/HoldPkg, offline)."""
import copy
import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LANE = RAIZ / "lab" / "swarm" / "w8-73-archpkg8"


def _carregar(nome):
    spec = importlib.util.spec_from_file_location(nome, LANE / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


checker = _carregar("archpkg8_checker")
gerador = _carregar("archpkg8_gerador")


class TestArchpkg8(unittest.TestCase):
    def setUp(self):
        self.doc = gerador.base()

    def rc(self, doc):
        return checker.validar(copy.deepcopy(doc))[0]

    def test_01_valido_deriva_pendente(self):
        rc, erros, deriva = checker.validar(self.doc)
        self.assertEqual((rc, erros), (0, []))
        self.assertEqual(deriva, ["linux-rodin", "linux-rodin-headers"])

    def test_02_fixtures_todas(self):
        fx = gerador.fixtures()
        self.assertGreaterEqual(
            sum(1 for _, r in fx.values() if r != 0), 12)
        for nome, (doc, esperado) in fx.items():
            with self.subTest(nome=nome):
                gravado = json.loads(
                    (LANE / "fixtures" / f"{nome}.json").read_text())
                self.assertEqual(gravado, doc)
                self.assertEqual(self.rc(doc), esperado)

    def test_03_gerador_check(self):
        r = subprocess.run(
            [sys.executable, "-B", str(LANE / "archpkg8_gerador.py"),
             "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_04_cli_valido_e_recusa(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE / "archpkg8_checker.py"),
             str(LANE / "fixtures" / "01-valido-sintetico.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("authorizes=false", ok.stdout)
        rec = subprocess.run(
            [sys.executable, "-B", str(LANE / "archpkg8_checker.py"),
             str(LANE / "fixtures" / "recusa-comando-pacman.json")],
            capture_output=True, text=True)
        self.assertEqual(rec.returncode, 2)
        self.assertIn("RECUSADO_NUNCA_EXECUTAR", rec.stdout)

    def test_05_authorizes_aninhado(self):
        self.doc["ledger"][0]["authorizes"] = True
        self.assertEqual(self.rc(self.doc), 1)

    def test_06_bool_nao_e_int_e_int_nao_e_bool(self):
        d = copy.deepcopy(self.doc)
        d["intencao"]["hw_percent"] = True
        self.assertEqual(self.rc(d), 1)
        d = copy.deepcopy(self.doc)
        d["intencao"]["nao_flashable"] = 1
        self.assertEqual(self.rc(d), 1)

    def test_07_par_kernel_headers_obrigatorio(self):
        for i in (2, 3):
            d = copy.deepcopy(self.doc)
            removido = d["ledger"].pop(i)["pacote"]
            d["deriva_declarada"]["pendentes"].remove(removido)
            self.assertEqual(self.rc(d), 1, removido)

    def test_08_janela_temporal_limites(self):
        # expira exatamente ref+180 passa; ref+181 reprova.
        d = copy.deepcopy(self.doc)
        for e in d["ledger"][2:]:
            e["expira_em"] = "2027-06-24"
        self.assertEqual(self.rc(d), 0)
        for e in d["ledger"][2:]:
            e["expira_em"] = "2027-06-25"
        self.assertEqual(self.rc(d), 1)

    def test_09_deriva_parcial_ou_extra_reprova(self):
        for obs in (["linux-rodin"], ["linux"], ["linux-rodin",
                                                "linux-rodin-headers"]):
            d = copy.deepcopy(self.doc)
            d["observado_declarado"]["ignorepkg"] = obs
            self.assertEqual(self.rc(d), 1, obs)

    def test_10_holdpkg_exato_e_deriva_hold(self):
        d = copy.deepcopy(self.doc)
        d["observado_declarado"]["holdpkg"] = ["glibc"]
        self.assertEqual(self.rc(d), 1)
        d = copy.deepcopy(self.doc)
        d["ledger"].insert(0, gerador._entrada(
            "kmod", "HoldPkg", "protecao-remocao-acidental", None,
            "nunca-sem-ok-explicito"))
        d["observado_declarado"]["holdpkg"] = ["glibc", "kmod", "pacman"]
        self.assertEqual(self.rc(d), 1)

    def test_11_chaves_exatas_todos_niveis(self):
        for caminho in ((), ("intencao",), ("aparelho",), ("gates",),
                        ("observado_declarado",), ("deriva_declarada",)):
            d = copy.deepcopy(self.doc)
            alvo = d
            for c in caminho:
                alvo = alvo[c]
            alvo["surpresa"] = 1
            self.assertEqual(self.rc(d), 1, caminho)

    def test_12_tokens_perigosos_rc2(self):
        for tok in ("pacman -S linux-rodin", "--noconfirm", "makepkg -si",
                    "dd if=/dev/block/x", "SigLevel = Never"):
            d = copy.deepcopy(self.doc)
            d["ledger"][2]["motivo_codigo"] = tok
            self.assertEqual(self.rc(d), 2, tok)

    def test_13_pendente_nunca_aplicado(self):
        for campo, valor in (("estado_ignorepkg", "aplicado"),
                             ("ignorepkg_aplicado_no_aparelho", True)):
            d = copy.deepcopy(self.doc)
            d["aparelho"][campo] = valor
            self.assertEqual(self.rc(d), 1, campo)

    def test_14_doc_e_scan_lane(self):
        doc = (RAIZ / "docs" / "swarm" / "w8-73-archpkg8.md").read_text()
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "pendente", "w1-73-archpkg", "w3-73-pac3"):
            self.assertIn(trecho, doc)
        proibido_home = "/" + "home" + "/"
        ip = re.compile(r"\b\d{1,3}(\.\d{1,3}){3}\b")
        arquivos = [p for p in LANE.rglob("*") if p.is_file()] + [
            RAIZ / "docs" / "swarm" / "w8-73-archpkg8.md",
            Path(__file__)]
        for p in arquivos:
            texto = p.read_text(encoding="utf-8")
            self.assertNotIn(proibido_home, texto, str(p))
            self.assertIsNone(ip.search(texto), str(p))


if __name__ == "__main__":
    unittest.main(verbosity=2)
