"""Testes gates8 (w8-73-gates8): custodia temporal, fail-closed.

NAO-FLASHABLE, HW=0, G0-G5 nenhum cumprido; so matriz/fixtures locais.
"""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab/swarm/w8-73-gates8"
sys.path.insert(0, str(LANE_DIR))


def _load(nome):
    spec = importlib.util.spec_from_file_location(
        nome, LANE_DIR / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


policy = _load("gates8_policy")
checker = _load("gates8_checker")
gen = _load("gates8_gen")
MATRIZ = json.loads((LANE_DIR / "matriz.json").read_text(encoding="utf-8"))
FIXTURES = sorted((LANE_DIR / "fixtures").glob("*.json"))


class Gates8Test(unittest.TestCase):
    def test_matriz_passa_no_teto_bloqueado(self):
        self.assertEqual(checker.check(MATRIZ), [])
        self.assertEqual(MATRIZ["veredito"], policy.TETO)
        self.assertIs(MATRIZ["authorizes"], False)
        self.assertEqual(MATRIZ["hw"], 0)
        self.assertEqual(MATRIZ["gates_cumpridos"], [])

    def test_todos_gates_nao_cumpridos_sem_evidencia(self):
        self.assertEqual([g["gate"] for g in MATRIZ["gates"]],
                         list(policy.GATE_IDS))
        for g in MATRIZ["gates"]:
            self.assertEqual(g["estado"], "nao-cumprido")
            self.assertIsNone(g["evidencia_sha256"])
            self.assertTrue(g["faltam"])

    def test_fixtures_negativas_todas_bloqueiam(self):
        negativas = [p for p in FIXTURES if p.name.startswith("fail-")]
        self.assertGreaterEqual(len(negativas), 12)
        for p in negativas:
            with self.subTest(fixture=p.name):
                dados = json.loads(p.read_text(encoding="utf-8"))
                self.assertNotEqual(checker.check(dados), [])

    def test_fixture_pass_igual_matriz(self):
        dados = json.loads(
            (LANE_DIR / "fixtures/pass-politica.json")
            .read_text(encoding="utf-8"))
        self.assertEqual(dados, MATRIZ)
        self.assertEqual(checker.check(dados), [])

    def test_gen_deterministico(self):
        self.assertEqual(gen.build_matriz(), MATRIZ)
        self.assertEqual(set(gen.build_fixtures()),
                         {p.stem for p in FIXTURES})

    def test_elo_recomputado_e_genesis(self):
        ex = MATRIZ["exemplos_cadeia"]
        self.assertEqual(ex["entradas"][0]["anterior_sha256"],
                         policy.GENESIS)
        for e in ex["entradas"]:
            self.assertEqual(e["elo_sha256"], policy.elo_sha256(
                e["anterior_sha256"], e["gate"], ex["commit_sha"],
                e["evidencia_sha256"], e["registrado_em"], e["nonce"]))

    def test_elo_muda_com_commit_e_nonce(self):
        base = policy.elo_sha256("a" * 64, "G0", "b" * 40, "c" * 64,
                                 "2026-12-25T00:00:00-03:00", "n1")
        outro_commit = policy.elo_sha256(
            "a" * 64, "G0", "d" * 40, "c" * 64,
            "2026-12-25T00:00:00-03:00", "n1")
        outro_nonce = policy.elo_sha256(
            "a" * 64, "G0", "b" * 40, "c" * 64,
            "2026-12-25T00:00:00-03:00", "n2")
        self.assertNotEqual(base, outro_commit)
        self.assertNotEqual(base, outro_nonce)

    def test_frescor_fronteiras_inclusivas(self):
        tz = timezone(timedelta(hours=-3))
        avaliado = datetime(2026, 12, 26, tzinfo=tz)
        exato = avaliado - timedelta(hours=72)
        self.assertEqual(policy.classificar_frescor(
            exato, avaliado, 72, 120), "fresca")
        self.assertEqual(policy.classificar_frescor(
            exato - timedelta(seconds=1), avaliado, 72, 120), "expirada")
        self.assertEqual(policy.classificar_frescor(
            avaliado + timedelta(seconds=120), avaliado, 72, 120), "fresca")
        self.assertEqual(policy.classificar_frescor(
            avaliado + timedelta(seconds=121), avaliado, 72, 120), "futura")

    def test_parse_ts_exige_timezone(self):
        self.assertIsNone(policy.parse_ts("2026-12-26T00:00:00"))
        self.assertIsNone(policy.parse_ts("ontem"))
        self.assertIsNone(policy.parse_ts(None))
        self.assertIsNotNone(policy.parse_ts("2026-12-26T00:00:00-03:00"))

    def test_mutacoes_topo_fail_closed(self):
        for campo, ruim in (("authorizes", 0), ("flashable", "false"),
                            ("executar", None), ("hw", True),
                            ("hw", "0"), ("veredito", "PASS")):
            m = copy.deepcopy(MATRIZ)
            m[campo] = ruim
            self.assertNotEqual(checker.check(m), [], f"{campo}={ruim!r}")

    def test_nao_dict_bloqueia(self):
        for ruim in (None, [], "PASS", 0, True):
            self.assertEqual(checker.check(ruim), ["nao-dict"])

    def test_gate_extra_ou_ausente_bloqueia(self):
        m = copy.deepcopy(MATRIZ)
        m["gates"] = m["gates"][:-1]
        self.assertIn("gates-quantidade", checker.check(m))
        m = copy.deepcopy(MATRIZ)
        m["gates"][0]["extra"] = 1
        self.assertIn("gate-0-chaves", checker.check(m))

    def test_revogado_malformado_bloqueia(self):
        m = copy.deepcopy(MATRIZ)
        m["revogados"] = ["0" * 64]
        self.assertIn("revogados-invalido", checker.check(m))

    def test_cadeia_curta_bloqueia(self):
        m = copy.deepcopy(MATRIZ)
        m["exemplos_cadeia"]["entradas"] = \
            m["exemplos_cadeia"]["entradas"][:2]
        self.assertIn("cadeia-curta", checker.check(m))

    def _cli(self, *args):
        return subprocess.run(
            [sys.executable, str(LANE_DIR / "gates8_checker.py"), *args],
            capture_output=True, text=True, timeout=30)

    def test_cli_matriz_exit0_teto(self):
        r = self._cli()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(policy.TETO, r.stdout)

    def test_cli_fixture_negativa_exit1(self):
        r = self._cli(str(LANE_DIR / "fixtures/fail-nonce-replay.json"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("nonce-replay", r.stdout)

    def test_cli_ilegivel_exit1(self):
        r = self._cli(str(LANE_DIR / "fixtures/nao-existe.json"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("ilegivel", r.stdout)


if __name__ == "__main__":
    unittest.main()
