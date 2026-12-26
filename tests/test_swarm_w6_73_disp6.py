"""Testes da lane w6-73-disp6 (pipeline de cor DRM, fail-closed, NAO-FLASHABLE)."""
import copy
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w6-73-disp6"
spec = importlib.util.spec_from_file_location("disp6_check_cor",
                                              LAB / "disp6_check_cor.py")
dc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dc)

FIXTURES = sorted((LAB / "fixtures").glob("*.json"))
PASS = [p for p in FIXTURES if p.name.startswith("pass_")]
FAIL = [p for p in FIXTURES if p.name.startswith("fail_")]


def carregar(p):
    return dc.carregar(p.read_text(encoding="utf-8"))


def fixture(nome):
    return carregar(LAB / "fixtures" / f"{nome}.json")


class Disp6(unittest.TestCase):
    def test_matriz_canonica_null_honesto(self):
        d = carregar(LAB / "matriz.json")
        dc.validar(d)
        self.assertEqual(d["estado"], "NAO_EXTRAIDO")
        self.assertIsNone(d["cor"])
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

    def test_lut_tamanho_recalculado(self):
        # 256 entradas x 3 canais x ceil(16/8)=2 -> 1536 bytes.
        lut = fixture("pass_srgb_luts")["cor"]["degamma_lut"]
        self.assertEqual(lut["tamanho_bytes"], 256 * 3 * 2)
        # 1024 x 3 x ceil(12/8)=2 -> 6144; 16 x 3 x ceil(10/8)=2 -> 96.
        lut = fixture("pass_p3_gamma_ctm")["cor"]["gamma_lut"]
        self.assertEqual(lut["tamanho_bytes"], 1024 * 3 * 2)
        lut = fixture("pass_p3_hlg_hdr_minimo")["cor"]["degamma_lut"]
        self.assertEqual(lut["tamanho_bytes"], 16 * 3 * 2)

    def test_ctm_soma_linha_e_identidade(self):
        coef = fixture("pass_bt709_linear_so_ctm")["cor"]["ctm"][
            "coeficientes_milli"]
        for linha in range(3):
            self.assertEqual(sum(coef[linha * 3:linha * 3 + 3]), 1000)
        mut = fixture("pass_p3_gamma_ctm")
        mut["cor"]["ctm"]["coeficientes_milli"][0] += 1  # quebra a soma
        with self.assertRaises(dc.Falha):
            dc.validar(mut)

    def test_hdr_cruzamentos(self):
        d = fixture("pass_bt2020_pq_hdr")
        self.assertEqual(d["cor"]["curva"], "pq")
        self.assertTrue(d["cor"]["hdr"]["suportado"])
        for fn in (lambda m: m["cor"].update(bits_por_componente=8),
                   lambda m: m["cor"].update(espaco_cor="bt709"),
                   lambda m: m["cor"]["hdr"].update(max_fall_nits=801),
                   lambda m: m["cor"]["hdr"].update(suportado=False)):
            mut = copy.deepcopy(d)
            fn(mut)
            with self.assertRaises(dc.Falha):
                dc.validar(mut)

    def test_brilho_total_recalculado(self):
        b = fixture("pass_p3_gamma_ctm")["cor"]["brilho"]
        self.assertEqual(b["total_niveis"],
                         b["nivel_max"] - b["nivel_min"] + 1)
        mut = fixture("pass_srgb_luts")
        mut["cor"]["brilho"]["nivel_min"] = 1  # total deixa de fechar
        with self.assertRaises(dc.Falha):
            dc.validar(mut)

    def test_gamma_milli_sse_curva_gamma(self):
        d = fixture("pass_p3_gamma_ctm")
        self.assertEqual(d["cor"]["gamma_milli"], 2200)
        mut = copy.deepcopy(d)
        mut["cor"]["curva"] = "srgb"  # gamma_milli vira dado solto
        with self.assertRaises(dc.Falha):
            dc.validar(mut)

    def test_mutacoes_travas_do_topo(self):
        base = fixture("pass_srgb_luts")
        mutacoes = [
            lambda d: d.update(verdict="PASS"),
            lambda d: d.update(authorizes=True),
            lambda d: d.update(authorizes=0),
            lambda d: d.update(flashable=True),
            lambda d: d.update(hw_executado=True),
            lambda d: d.update(hw_executado=1),
            lambda d: d["gates"].update(qemu="PASS"),
            lambda d: d.update(kernel="6.6"),
            lambda d: d.update(lane="w5-73-disp5"),
            lambda d: d["painel"].update(altura=2400),
            lambda d: d.update(estado="QUORUM"),
            lambda d: d.pop("cor"),
        ]
        for fn in mutacoes:
            d = copy.deepcopy(base)
            fn(d)
            with self.assertRaises(dc.Falha):
                dc.validar(d)

    def test_mutacoes_cor(self):
        base = fixture("pass_srgb_luts")
        mutacoes = [
            lambda d: d["cor"].update(codificacao="ycbcr422"),
            lambda d: d["cor"]["degamma_lut"].update(entradas=8192),
            lambda d: d["cor"].update(degamma_lut=None, gamma_lut=None),
            lambda d: d["proveniencia"].update(fonte="datasheet"),
            lambda d: d["cor"]["brilho"].update(nivel_max=8191),
            lambda d: d["cor"].update(curva="hlg"),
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
        script = str(LAB / "disp6_check_cor.py")
        ok = subprocess.run([sys.executable, script, str(LAB / "matriz.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("PASS", ok.stdout)
        ruim = subprocess.run(
            [sys.executable, script,
             str(LAB / "fixtures" / "fail_ctm_soma_linha.json")],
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
        doc = (ROOT / "docs/swarm/w6-73-disp6.md").read_text(encoding="utf-8")
        for trecho in ("BLOCKED", "NAO-FLASHABLE", "authorizes=false",
                       "1220", "NAO_EXTRAIDO", "w6-73-disp6"):
            self.assertIn(trecho, doc)
        proibido = "/" + "ho" + "me/"
        ip = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
        arquivos = [LAB / "disp6_check_cor.py", LAB / "README.md",
                    LAB / "matriz.json", ROOT / "docs/swarm/w6-73-disp6.md",
                    pathlib.Path(__file__)] + FIXTURES
        for p in arquivos:
            texto = p.read_text(encoding="utf-8")
            self.assertNotIn(proibido, texto, str(p))
            self.assertIsNone(ip.search(texto), str(p))


if __name__ == "__main__":
    unittest.main()
