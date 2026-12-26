import copy, json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab/swarm/w13-73-import13"))
from import13_checker import check
from import13_plan import PASS, BLOCK
PLAN = json.loads((ROOT / "lab/swarm/w13-73-import13/plano_exemplo.json").read_text())

class Import13(unittest.TestCase):
    def mut(self, fn):
        p = copy.deepcopy(PLAN); fn(p); return check(p)
    def blocked(self, fn):
        v = self.mut(fn); self.assertEqual(v[0], BLOCK, v); self.assertGreater(len(v), 1)
    def test_pass(self): self.assertEqual(check(copy.deepcopy(PLAN)), [PASS])
    def test_authorizes_true(self): self.blocked(lambda p: p.update(authorizes=True))
    def test_authorizes_str(self): self.blocked(lambda p: p.update(authorizes="false"))
    def test_flashable(self): self.blocked(lambda p: p.update(flashable=True))
    def test_hw1(self): self.blocked(lambda p: p.update(hw_evidence=1))
    def test_hw_bool(self): self.blocked(lambda p: p.update(hw_evidence=False))
    def test_parcial(self): self.blocked(lambda p: p.update(parcial_autorizado=True))
    def test_atomicidade(self): self.blocked(lambda p: p.update(atomicidade="parcial"))
    def test_preservation_delete(self): self.blocked(lambda p: p["preservation"].update(delete=True))
    def test_preservation_move(self): self.blocked(lambda p: p["preservation"].update(move=0))
    def test_sha_antes_depois(self): self.blocked(lambda p: p["entries"][0].update(sha256_depois="0"*64))
    def test_nao_preservado(self): self.blocked(lambda p: p["entries"][0].update(preservado=False))
    def test_clobber_copiar_sobre_existente(self):
        self.blocked(lambda p: p["entries"][0].update(destino_sha256=p["entries"][0]["sha256_depois"]))
    def test_skip_divergente(self): self.blocked(lambda p: p["entries"][1].update(destino_sha256="f"*64))
    def test_skip_ausente(self): self.blocked(lambda p: p["entries"][1].update(destino_sha256=None))
    def test_acao_sobrescrever(self): self.blocked(lambda p: p["entries"][0].update(acao="sobrescrever"))
    def test_destino_duplicado(self): self.blocked(lambda p: p["entries"][2].update(destino=p["entries"][0]["destino"]))
    def test_origem_escape(self): self.blocked(lambda p: p["entries"][0].update(origem="staging/../etc/x"))
    def test_destino_fora_owns(self): self.blocked(lambda p: p["entries"][0].update(destino="drivers/x.py"))
    def test_ordem_buraco(self): self.blocked(lambda p: p["entries"][2].update(ordem=4))
    def test_dependencia_futura(self):
        self.blocked(lambda p: p["entries"][0].update(depende_de=[p["entries"][2]["origem"]]))
    def test_dependencia_desconhecida(self): self.blocked(lambda p: p["entries"][0].update(depende_de=["staging/zzz"]))
    def test_lote_salto(self): self.blocked(lambda p: p["entries"][2].update(lote=3))
    def test_lote_regride(self): self.blocked(lambda p: p["entries"][2].update(lote=1, ordem=3) or p["entries"][1].update(lote=2))
    def test_totals(self): self.blocked(lambda p: p["totals"].update(preservados=2))
    def test_campo_extra(self): self.blocked(lambda p: p.update(extra=1))
    def test_proibidos_sem_apagar(self): self.blocked(lambda p: p.update(proibidos=[x for x in p["proibidos"] if x != "apagar-staging"]))
    def test_metodo_exec(self): self.blocked(lambda p: p.update(metodo="git push depois"))
    def test_kernel_errado(self): self.blocked(lambda p: p.update(kernel="6.6"))
    def test_acoes_agora(self): self.blocked(lambda p: p.update(acoes_agora=["copiar"]))

if __name__ == "__main__":
    unittest.main()
