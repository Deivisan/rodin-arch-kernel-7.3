"""Testes da lane w5-73-disp5 (composicao DRM, fail-closed, NAO-FLASHABLE)."""
import copy
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w5-73-disp5"
spec = importlib.util.spec_from_file_location("disp5_check_planos",
                                              LAB / "disp5_check_planos.py")
dc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dc)

FIXTURES = sorted((LAB / "fixtures").glob("*.json"))
PASS = [p for p in FIXTURES if p.name.startswith("pass_")]
FAIL = [p for p in FIXTURES if p.name.startswith("fail_")]


def carregar(p):
    return dc.carregar(p.read_text(encoding="utf-8"))


def fixture(nome):
    return carregar(LAB / "fixtures" / f"{nome}.json")


class Disp5(unittest.TestCase):
    def test_matriz_canonica_null_honesto(self):
        d = carregar(LAB / "matriz.json")
        dc.validar(d)
        self.assertEqual(d["estado"], "NAO_EXTRAIDO")
        self.assertIsNone(d["composicao"])
        self.assertIsNone(d["proveniencia"])
        self.assertEqual(d["painel"], {"largura": 1220, "altura": 2712})
        self.assertEqual(d["verdict"], "BLOCKED")
        self.assertIs(d["authorizes"], False)
        self.assertIs(d["flashable"], False)
        self.assertEqual(d["hw_executado"], 0)
        self.assertEqual(set(d["gates"].values()), {"NAO-RODADO"})

    def test_fixtures_pass(self):
        self.assertGreaterEqual(len(PASS), 5)
        for p in PASS:
            with self.subTest(p.name):
                dc.validar(carregar(p))

    def test_fixtures_fail(self):
        self.assertGreaterEqual(len(FAIL), 12)
        for p in FAIL:
            with self.subTest(p.name):
                with self.assertRaises(dc.Falha):
                    dc.validar(carregar(p))

    def test_total_fixtures_e_sem_orfas(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        self.assertEqual(len(PASS) + len(FAIL), len(FIXTURES))
        for p in FIXTURES:  # 1 linha, JSON objeto
            texto = p.read_text(encoding="utf-8")
            self.assertEqual(texto.count("\n"), 1, p.name)
            self.assertIsInstance(json.loads(texto), dict, p.name)

    def test_extraido_mas_blocked(self):
        for p in PASS:
            d = carregar(p)
            if d["estado"] != "EXTRAIDO":
                continue
            self.assertEqual(d["verdict"], "BLOCKED", p.name)
            self.assertIs(d["authorizes"], False, p.name)
            self.assertIs(d["flashable"], False, p.name)
            self.assertEqual(d["hw_executado"], 0, p.name)

    def test_stride_e_tamanho_recalculados(self):
        # BG24: 2712*3=8136 -> align_up(.,64)=8192; tamanho=8192*1220.
        fb = fixture("pass_rot90_bg24_alinhamento")["composicao"]["fb_primario"]
        self.assertEqual(fb["stride_bytes"], 8192)
        self.assertEqual(fb["tamanho_bytes"], 8192 * 1220)
        # XR24: 1220*4=4880 -> align_up(.,64)=4928; tamanho=4928*2712.
        fb = fixture("pass_primary_apenas_xr24")["composicao"]["fb_primario"]
        self.assertEqual(fb["stride_bytes"], 4928)
        self.assertEqual(fb["tamanho_bytes"], 4928 * 2712)

    def test_rotacao_troca_eixos(self):
        d = fixture("pass_rot90_bg24_alinhamento")
        fb = d["composicao"]["fb_primario"]
        self.assertEqual((fb["largura"], fb["altura"]), (2712, 1220))
        mut = copy.deepcopy(d)
        mut["composicao"]["fb_primario"].update(largura=1220, altura=2712)
        with self.assertRaises(dc.Falha):
            dc.validar(mut)

    def test_zpos_e_cursor_no_topo(self):
        d = fixture("pass_primary_overlay_cursor")
        planos = d["composicao"]["planos"]
        self.assertEqual(sorted(p["zpos"] for p in planos), [0, 1, 2])
        cursor = next(p for p in planos if p["tipo"] == "cursor")
        self.assertEqual(cursor["zpos"], 2)
        mut = copy.deepcopy(d)
        mut["composicao"]["planos"][2]["formatos"] = ["XR24"]
        with self.assertRaises(dc.Falha):  # cursor sem alpha
            dc.validar(mut)

    def test_mutacoes_travas_do_topo(self):
        base = fixture("pass_primary_overlay_cursor")
        mutacoes = [
            lambda d: d.update(verdict="PASS"),
            lambda d: d.update(authorizes=True),
            lambda d: d.update(authorizes=0),
            lambda d: d.update(flashable=True),
            lambda d: d.update(hw_executado=True),
            lambda d: d.update(hw_executado=1),
            lambda d: d["gates"].update(qemu="PASS"),
            lambda d: d.update(kernel="6.6"),
            lambda d: d.update(lane="w4-73-disp4"),
            lambda d: d["painel"].update(altura=2400),
            lambda d: d.update(estado="QUORUM"),
            lambda d: d.pop("composicao"),
        ]
        for fn in mutacoes:
            d = copy.deepcopy(base)
            fn(d)
            with self.assertRaises(dc.Falha):
                dc.validar(d)

    def test_mutacoes_composicao(self):
        base = fixture("pass_primary_overlay_cursor")
        mutacoes = [
            lambda d: d["composicao"]["planos"][0].update(
                escala_max_milli=2000),
            lambda d: d["composicao"]["planos"][1].update(
                escala_min_milli=2000, escala_max_milli=500),
            lambda d: d["composicao"]["fb_primario"].update(
                alinhamento_bytes=8192),
            lambda d: d["composicao"]["planos"][0].update(rotacoes=[90]),
            lambda d: d["composicao"].update(planos=[]),
            lambda d: d["proveniencia"].update(fonte="datasheet"),
        ]
        for fn in mutacoes:
            d = copy.deepcopy(base)
            fn(d)
            with self.assertRaises(dc.Falha):
                dc.validar(d)

    def test_json_estrito(self):
        with self.assertRaises(dc.Falha):
            dc.carregar('{"a": 1, "a": 2}')
        with self.assertRaises(dc.Falha):
            dc.carregar('{"a": NaN}')
        with self.assertRaises(dc.Falha):
            dc.carregar('{"a": Infinity}')
        with self.assertRaises(dc.Falha):
            dc.carregar("nao-json")

    def test_cli_exit_codes(self):
        script = str(LAB / "disp5_check_planos.py")
        ok = subprocess.run([sys.executable, script, str(LAB / "matriz.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("PASS", ok.stdout)
        ruim = subprocess.run(
            [sys.executable, script,
             str(LAB / "fixtures" / "fail_stride_errado.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1, ruim.stdout + ruim.stderr)
        self.assertIn("FAIL", ruim.stdout)
        sem_args = subprocess.run([sys.executable, script],
                                  capture_output=True, text=True)
        self.assertEqual(sem_args.returncode, 2)

    def test_run_sh(self):
        r = subprocess.run(["sh", str(LAB / "run.sh")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("FAIL", r.stdout)

    def test_doc_e_sem_vazamento(self):
        doc = (ROOT / "docs/swarm/w5-73-disp5.md").read_text(encoding="utf-8")
        for trecho in ("BLOCKED", "NAO-FLASHABLE", "authorizes=false",
                       "1220", "NAO_EXTRAIDO", "w5-73-disp5"):
            self.assertIn(trecho, doc)
        proibido = "/" + "ho" + "me/"
        ip = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
        arquivos = [LAB / "disp5_check_planos.py", LAB / "README.md",
                    LAB / "matriz.json", ROOT / "docs/swarm/w5-73-disp5.md",
                    pathlib.Path(__file__)] + FIXTURES
        for p in arquivos:
            texto = p.read_text(encoding="utf-8")
            self.assertNotIn(proibido, texto, str(p))
            self.assertIsNone(ip.search(texto), str(p))


if __name__ == "__main__":
    unittest.main()
