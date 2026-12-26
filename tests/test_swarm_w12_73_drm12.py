"""Testes w12-73-drm12: desenho DRM atomic commit fail-closed.

NAO-FLASHABLE, HW=0, authorizes=false. So 1220x2712 e conhecido;
timing/refresh/pixel-clock sempre null.
"""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LANE_DIR = RAIZ / "lab" / "swarm" / "w12-73-drm12"
sys.path.insert(0, str(LANE_DIR))

from drm12_checker import Drm12Error, carregar, validar, validar_texto  # noqa: E402
from drm12_model import FASES_COMMIT, FASES_TESTE  # noqa: E402

FIXTURES = LANE_DIR / "fixtures"

MOTIVOS_FAIL = {
    "fail-01-authorizes": "authorizes",
    "fail-02-flashable": "flashable",
    "fail-03-hw": "hw_executado",
    "fail-04-gate-pass": "gates.dtc",
    "fail-05-timing-painel": "painel.timing",
    "fail-06-refresh": "refresh_millihz",
    "fail-07-pixel-clock": "pixel_clock_hz",
    "fail-08-painel-errado": "painel.largura",
    "fail-09-chave-extra": "chaves",
    "fail-10-float": "float",
    "fail-11-bool-int": "hw_executado",
    "fail-12-test-only-nonblock": "test_only",
    "fail-13-modeset-sem-allow": "allow_modeset",
    "fail-14-async-geometria": "async_flip",
    "fail-15-async-sem-fb": "async_flip exige mudanca de fb",
    "fail-16-evento-sem-nonblock": "page_flip_event exige nonblock",
    "fail-17-nonblock-sem-fence": "nonblock exige fence_saida",
    "fail-18-dst-fora": "fora do painel",
    "fail-19-escala": "escala",
    "fail-20-plano-sem-fb": "tipo plano exige fb_presente",
    "fail-21-desativar-com-fb": "desativar nao mantem fb",
    "fail-22-fases-ordem": "fases fora de ordem",
    "fail-23-overlay-afirmado": "planos_overlay",
    "fail-24-formatos-afirmados": "formatos",
    "fail-25-proveniencia": "proveniencia",
    "fail-26-desenho-null": "DESENHO sem desenho",
    "fail-27-nao-extraido-com-desenho": "NAO_EXTRAIDO com desenho",
    "fail-28-cor": "propriedades_cor",
    "fail-29-verdict": "verdict",
    "fail-30-evento-divergente": "evento deve casar",
    "fail-31-src-negativo": "origem negativa",
    "fail-32-rollback": "rollback",
}


def _ler(nome):
    return (FIXTURES / f"{nome}.json").read_text(encoding="utf-8")


def _pass(nome="pass-03-plano-blocking"):
    return json.loads(_ler(nome))


class TestDrm12(unittest.TestCase):
    def test_matriz_canonica_null_honesto(self):
        doc = validar_texto(
            (LANE_DIR / "matriz.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["estado"], "NAO_EXTRAIDO")
        self.assertIsNone(doc["desenho"])
        self.assertIsNone(doc["proveniencia"])
        self.assertEqual(doc["painel"],
                         {"largura": 1220, "altura": 2712, "timing": None})

    def test_travas_do_topo(self):
        doc = _pass()
        self.assertEqual(doc["verdict"], "BLOCKED")
        self.assertIs(doc["authorizes"], False)
        self.assertIs(doc["flashable"], False)
        self.assertEqual(doc["hw_executado"], 0)
        self.assertEqual(set(doc["gates"].values()), {"NAO-RODADO"})

    def test_fixtures_pass(self):
        nomes = sorted(p.stem for p in FIXTURES.glob("pass-*.json"))
        self.assertGreaterEqual(len(nomes), 6)
        for nome in nomes:
            with self.subTest(nome=nome):
                validar_texto(_ler(nome))

    def test_fixtures_fail_motivo(self):
        self.assertGreaterEqual(len(MOTIVOS_FAIL), 12)
        for nome, trecho in MOTIVOS_FAIL.items():
            with self.subTest(nome=nome):
                with self.assertRaises(Drm12Error) as ctx:
                    validar_texto(_ler(nome))
                self.assertIn(trecho, str(ctx.exception))

    def test_contagem_e_orfas(self):
        em_disco = {p.stem for p in FIXTURES.glob("*.json")}
        pass_ = {n for n in em_disco if n.startswith("pass-")}
        fail = {n for n in em_disco if n.startswith("fail-")}
        self.assertEqual(em_disco, pass_ | fail)
        self.assertEqual(fail, set(MOTIVOS_FAIL))
        self.assertGreaterEqual(len(fail), 12)

    def test_timing_sempre_null(self):
        for nome in ("pass-02-teste", "pass-05-modeset"):
            doc = _pass(nome)
            modo = doc["desenho"]["modo"]
            self.assertIsNone(modo["timing"])
            self.assertIsNone(modo["refresh_millihz"])
            self.assertIsNone(modo["pixel_clock_hz"])
            for campo in ("timing", "refresh_millihz", "pixel_clock_hz"):
                mut = copy.deepcopy(doc)
                mut["desenho"]["modo"][campo] = 1
                with self.assertRaises(Drm12Error):
                    validar(mut)

    def test_topologia_desconhecida_null(self):
        topo = _pass()["desenho"]["topologia"]
        self.assertEqual(topo["crtc_logicos"], 1)
        for campo in ("encoders", "planos_overlay", "planos_cursor",
                      "formatos", "modificadores", "rotacoes",
                      "zpos_max", "escala_min_milli", "escala_max_milli"):
            self.assertIsNone(topo[campo], campo)
            mut = _pass()
            mut["desenho"]["topologia"][campo] = 1
            with self.assertRaises(Drm12Error):
                validar(mut)

    def test_geometria_1x1_dentro_do_painel(self):
        doc = _pass("pass-08-plano-geometria-1x1")
        plano = doc["desenho"]["transacao"]["plano"]
        self.assertEqual(plano["src"]["largura"], plano["dst"]["largura"])
        self.assertLessEqual(
            plano["dst"]["x"] + plano["dst"]["largura"], 1220)
        self.assertLessEqual(
            plano["dst"]["y"] + plano["dst"]["altura"], 2712)

    def test_fases_por_tipo(self):
        self.assertEqual(
            _pass("pass-02-teste")["desenho"]["transacao"]["fases"],
            FASES_TESTE)
        self.assertEqual(
            _pass("pass-05-modeset")["desenho"]["transacao"]["fases"],
            FASES_COMMIT)

    def test_cruzamentos_flags_mutacao(self):
        mut = _pass("pass-07-async-flip")
        mut["desenho"]["transacao"]["flags"]["allow_modeset"] = True
        with self.assertRaises(Drm12Error):
            validar(mut)
        mut = _pass()
        mut["desenho"]["transacao"]["mudancas"]["rota_conector"] = True
        with self.assertRaises(Drm12Error):
            validar(mut)

    def test_mutacoes_travas(self):
        for campo, valor in (("authorizes", 0), ("flashable", 0),
                             ("verdict", "OK"), ("kernel", "6.6"),
                             ("lane", "outra"), ("schema", "x")):
            mut = _pass()
            mut[campo] = valor
            with self.subTest(campo=campo):
                with self.assertRaises(Drm12Error):
                    validar(mut)

    def test_json_estrito(self):
        with self.assertRaises(Drm12Error):
            carregar('{"a": 1, "a": 2}')
        with self.assertRaises(Drm12Error):
            carregar('{"a": NaN}')
        with self.assertRaises(Drm12Error):
            carregar('{"a": Infinity}')
        with self.assertRaises(Drm12Error):
            validar_texto("nao-json")
        with self.assertRaises(Drm12Error):
            validar_texto("[]")

    def test_cli_exit_codes(self):
        cli = str(LANE_DIR / "drm12_cli.py")
        ok = subprocess.run(
            [sys.executable, cli, str(LANE_DIR / "matriz.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        ruim = subprocess.run(
            [sys.executable, cli,
             str(FIXTURES / "fail-05-timing-painel.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1)
        uso = subprocess.run([sys.executable, cli],
                             capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)
        io = subprocess.run(
            [sys.executable, cli, str(LANE_DIR / "nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(io.returncode, 2)

    def test_run_sh(self):
        proc = subprocess.run(
            ["sh", str(LANE_DIR / "run.sh")],
            capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("BLOCKED", proc.stdout)

    def test_doc_sem_vazamento(self):
        doc = (RAIZ / "docs" / "swarm" / "w12-73-drm12.md").read_text(
            encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "1220", "2712", "timing"):
            self.assertIn(trecho, doc)
        for proibido in ("/ho" + "me/", "10" + "0.", "BEG" + "IN", "pass" + "word"):
            self.assertNotIn(proibido, doc)

    def test_desenho_mas_blocked(self):
        for nome in ("pass-04-plano-nonblock-evento", "pass-07-async-flip"):
            doc = validar(_pass(nome))
            self.assertEqual(doc["estado"], "DESENHO")
            self.assertEqual(doc["verdict"], "BLOCKED")
            self.assertIs(doc["authorizes"], False)


if __name__ == "__main__":
    unittest.main()
