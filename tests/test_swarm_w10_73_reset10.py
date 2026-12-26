"""Testes reset10: desenho fail-closed, HW=0, nunca executa."""
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "lab/swarm/w10-73-reset10"))
from reset10_model import validar_plano  # noqa: E402

FIX = RAIZ / "lab/swarm/w10-73-reset10/fixtures"


def _plano(nome):
    return json.loads((FIX / f"{nome}.json").read_text())


def test_fixtures_conformes():
    for f in sorted(FIX.glob("*.json")):
        erros = validar_plano(json.loads(f.read_text()))
        assert (not erros) == f.name.startswith("pass_"), (f.name, erros)


def test_contagem_minima():
    nomes = [f.name for f in FIX.glob("*.json")]
    assert len(nomes) >= 12
    assert sum(n.startswith("fail_") for n in nomes) >= 12


def test_meta_sempre_fechada_nos_pass():
    for f in FIX.glob("pass_*.json"):
        m = json.loads(f.read_text())["meta"]
        assert m == {"nao_flashable": True, "hw_percent": 0, "authorizes": False}


def test_executar_reprova():
    assert "execucao_proibida" in validar_plano(_plano("fail_executar"))


def test_authorizes_reprova():
    assert "meta_authorizes" in validar_plano(_plano("fail_authorizes"))


def test_hw_nao_zero_reprova():
    assert "meta_hw_nao_zero" in validar_plano(_plano("fail_hw_nao_zero"))


def test_deassert_sem_assert_reprova():
    erros = validar_plano(_plano("fail_deassert_sem_assert"))
    assert any(e.startswith("deassert_sem_assert") for e in erros)


def test_assert_duplo_e_sem_clock_reprovam():
    assert any(e.startswith("assert_duplo")
               for e in validar_plano(_plano("fail_assert_duplo")))
    assert any(e.startswith("assert_sem_clock")
               for e in validar_plano(_plano("fail_assert_sem_clock")))


def test_duracao_sem_fonte_reprova():
    erros = validar_plano(_plano("fail_hold_sem_fonte"))
    assert any(e.startswith("duracao_sem_fonte") for e in erros)


def test_simbolico_sem_gate_reprova():
    erros = validar_plano(_plano("fail_simbolico_sem_gate"))
    assert any(e.startswith("duracao_simbolica_sem_gate") for e in erros)


def test_poll_antes_settle_e_ignorado_reprovam():
    assert any(e.startswith("poll_antes_settle")
               for e in validar_plano(_plano("fail_poll_antes_settle")))
    assert any(e.startswith("poll_asserted_ignorado")
               for e in validar_plano(_plano("fail_poll_asserted_ignorado")))


def test_rollback_ausente_e_nao_lifo_reprovam():
    assert "rollback_ausente" in validar_plano(_plano("fail_rollback_ausente"))
    assert any(e.startswith("rollback_nao_lifo")
               for e in validar_plano(_plano("fail_rollback_nao_lifo")))
    assert validar_plano(_plano("pass_rollback_lifo_dois")) == []


def test_compartilhado_protegido():
    assert any(e.startswith("deassert_compartilhado_refcount")
               for e in validar_plano(_plano("fail_compartilhado_forcar")))
    assert any(e.startswith("pulso_em_compartilhado")
               for e in validar_plano(_plano("fail_pulso_compartilhado")))
    assert validar_plano(_plano("pass_compartilhado_sem_forcar")) == []


def test_obrigatorio_opcional():
    assert any(e.startswith("obrigatorio_ausente_ignorado")
               for e in validar_plano(_plano("fail_obrigatorio_ausente_ignorado")))
    assert validar_plano(_plano("pass_opcional_ausente")) == []


def test_plano_invalido_fail_closed():
    assert validar_plano(None) and validar_plano({}) and validar_plano({"meta": {}})


def test_doc_declara_travas():
    doc = (RAIZ / "docs/swarm/w10-73-reset10.md").read_text()
    for termo in ("NAO-FLASHABLE", "HW=0", "authorizes=false", "nunca executados"):
        assert termo in doc


import unittest as _unittest


class TestReset10(_unittest.TestCase):
    pass


for _nome, _fn in list(globals().items()):
    if _nome.startswith("test_") and callable(_fn):
        setattr(TestReset10, _nome, lambda self, f=_fn: f())

if __name__ == "__main__":
    _unittest.main()
