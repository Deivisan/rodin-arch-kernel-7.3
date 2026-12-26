import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w12-73-charger12"
CHECK = LANE / "charger12_check.py"
FIX = LANE / "fixtures"


def run(path):
    r = subprocess.run([sys.executable, "-B", str(CHECK), str(path)],
                       capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


class Charger12Test(unittest.TestCase):
    def test_pass_teto(self):
        rc, out = run(FIX / "pass-ignorepkg-travado.json")
        self.assertEqual(rc, 0)
        self.assertEqual(out["veredito"],
                         "IGNOREPKG_PENDENTE_TRAVADO_PEDIR_REVISAO_CARGA_PROIBIDA")
        self.assertEqual(out["bloqueadores"], [])

    def test_saida_nunca_autoriza(self):
        for f in sorted(FIX.glob("*.json")):
            _, out = run(f)
            self.assertIs(out["authorizes"], False, f.name)
            self.assertIs(out["carga_autorizada"], False, f.name)
            self.assertIs(out["flashable"], False, f.name)
            self.assertEqual(out["prova_hw"], 0, f.name)
            self.assertEqual(out["rotulo"], "NAO-FLASHABLE", f.name)

    def test_todas_fixtures_fail_bloqueiam(self):
        fails = sorted(FIX.glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            rc, out = run(f)
            self.assertEqual(rc, 1, f.name)
            self.assertTrue(out["bloqueadores"], f.name)

    def test_authorizes_true_e_string(self):
        for n in ("fail-authorizes-true.json", "fail-authorizes-string.json"):
            self.assertEqual(run(FIX / n)[0], 1, n)

    def test_flags_nao_estritas(self):
        for n in ("fail-executar-zero.json", "fail-upgrade-string.json",
                  "fail-prova-hw-bool.json"):
            self.assertEqual(run(FIX / n)[0], 1, n)

    def test_linha_ignorepkg_exata(self):
        for n in ("fail-linha-sem-pendente.json", "fail-linha-com-extra.json"):
            rc, out = run(FIX / n)
            self.assertEqual(rc, 1, n)
            self.assertIn("ignorepkg-linha-divergente-pendente-fora-ou-extra",
                          out["bloqueadores"])

    def test_mecanismo_so_ignorepkg(self):
        self.assertEqual(run(FIX / "fail-mecanismo-holdpkg.json")[0], 1)

    def test_desbloqueio_exige_ok(self):
        rc, out = run(FIX / "fail-desbloqueio-sem-ok.json")
        self.assertEqual(rc, 1)
        self.assertTrue(any(b.startswith("desbloqueio-exige")
                            for b in out["bloqueadores"]))

    def test_estado_e_evidencia_travados(self):
        for n in ("fail-estado-desbloqueado.json",
                  "fail-evidencia-promovida.json",
                  "fail-remover-autorizado.json"):
            self.assertEqual(run(FIX / n)[0], 1, n)

    def test_entradas_completas_sem_duplicar(self):
        for n in ("fail-entrada-ausente.json", "fail-entrada-duplicada.json",
                  "fail-entrada-desconhecida.json"):
            self.assertEqual(run(FIX / n)[0], 1, n)

    def test_risco_e_ordem_fixos(self):
        for n in ("fail-risco-rebaixado.json", "fail-ordem-trocada.json"):
            self.assertEqual(run(FIX / n)[0], 1, n)

    def test_campos_extras_bloqueiam(self):
        for n in ("fail-campo-extra-numerico.json",
                  "fail-campo-extra-plano.json"):
            self.assertEqual(run(FIX / n)[0], 1, n)

    def test_tokens_execucao(self):
        for n in ("fail-token-execucao.json", "fail-token-acentuado.json"):
            rc, out = run(FIX / n)
            self.assertEqual(rc, 1, n)
            self.assertIn("token-execucao", out["bloqueadores"])

    def test_erro_leitura_rc2(self):
        rc, out = run(FIX / "nao-existe.json")
        self.assertEqual(rc, 2)
        self.assertIs(out["authorizes"], False)

    def test_uso_sem_arg_rc2(self):
        r = subprocess.run([sys.executable, "-B", str(CHECK)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_doc_rotulos(self):
        doc = (ROOT / "docs/swarm/w12-73-charger12.md").read_text()
        for s in ("NAO-FLASHABLE", "prova_hw=0", "authorizes=false",
                  "IgnorePkg", "pendente travado"):
            self.assertIn(s, doc)

    def test_modulos_prefixados(self):
        mods = [p.name for p in LANE.glob("*.py")]
        self.assertTrue(mods)
        self.assertTrue(all(m.startswith("charger12_") for m in mods))

    def test_scan_lane_sem_identificador_ou_pyc(self):
        arquivos = [p for p in LANE.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        self.assertFalse(any(p.suffix == ".pyc" for p in arquivos))
        for p in arquivos:
            texto = p.read_text(encoding="utf-8", errors="ignore")
            self.assertIsNone(re.search(r"\b100\.\d+\.\d+\.\d+\b", texto), str(p))
            self.assertIsNone(re.search(r"/home/[A-Za-z0-9_.-]+/", texto), str(p))


if __name__ == "__main__":
    unittest.main()
