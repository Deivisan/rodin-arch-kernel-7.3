"""Testes counter10: desenho fail-closed, presenca null, HW=0."""
import json, pathlib, sys
RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "lab/swarm/w10-73-counter10"))
from counter10_model import validar_plano  # noqa: E402
FIX = RAIZ / "lab/swarm/w10-73-counter10/fixtures"

def _p(nome):
    return json.loads((FIX / f"{nome}.json").read_text())

def _tem(nome, prefixo):
    return any(e.startswith(prefixo) for e in validar_plano(_p(nome)))

def test_fixtures_conformes():
    for f in sorted(FIX.glob("*.json")):
        erros = validar_plano(json.loads(f.read_text()))
        assert (not erros) == f.name.startswith("pass_"), (f.name, erros)

def test_contagem_minima():
    nomes = [f.name for f in FIX.glob("*.json")]
    assert len(nomes) >= 12
    assert sum(n.startswith("fail_") for n in nomes) >= 12

def test_meta_e_presenca_nos_pass():
    for f in FIX.glob("pass_*.json"):
        p = json.loads(f.read_text())
        assert p["meta"] == {"nao_flashable": True, "hw_percent": 0,
                             "authorizes": False}
        assert p["presenca"] is None and p["compatible"] is None
        assert p["bloco"] is None

def test_presenca_nos_dois_sentidos_reprova():
    assert _tem("fail_presenca_true", "presenca_nao_null")
    assert _tem("fail_presenca_false", "presenca_nao_null")

def test_inventados_reprovam():
    for nome, cod in [("fail_compatible_inventado", "compatible_inventado"),
                      ("fail_bloco_inventado", "bloco_inventado"),
                      ("fail_gpio_inventado", "gpio_inventado"),
                      ("fail_leitura_inventada", "leitura_inventada")]:
        assert _tem(nome, cod), nome

def test_travas_meta():
    assert _tem("fail_executar", "execucao_proibida")
    assert _tem("fail_authorizes", "meta_authorizes")
    assert _tem("fail_hw_nao_zero", "meta_hw_nao_zero")
    assert _tem("fail_flashable", "meta_nao_flashable")

def test_quadratura_exige_par_ab():
    assert _tem("fail_quadratura_sem_b", "quadratura_sem_par_ab")
    assert validar_plano(_p("pass_quadratura_completa")) == []

def test_pulse_direction_exige_dois_sinais():
    assert _tem("fail_pulse_direction_sem_direction",
                "pulse_direction_sem_sinais")
    assert validar_plano(_p("pass_pulse_direction")) == []

def test_limites_fonte_ou_gate():
    assert _tem("fail_limite_sem_fonte", "limite_sem_fonte")
    assert _tem("fail_limite_sem_gate", "limite_simbolico_sem_gate")
    assert _tem("fail_ceiling_menor_floor", "ceiling_nao_maior_floor")
    assert validar_plano(_p("pass_limites_com_fonte")) == []

def test_preset_regras():
    assert _tem("fail_preset_index_sem_sinal", "preset_index_sem_sinal_index")
    assert _tem("fail_preset_sem_fonte", "preset_sem_fonte")
    assert _tem("fail_preset_fora_limites", "preset_fora_limites")

def test_eventos_regras():
    assert _tem("fail_overflow_ignorado", "evento_limite_ignorado")
    assert _tem("fail_evento_duplicado", "evento_duplicado")
    assert _tem("fail_threshold_sem_limiar", "threshold_sem_limiar_nem_gate")
    assert _tem("fail_limiar_fora", "limiar_fora_limites")

def test_pareamento_enable_disable():
    assert _tem("fail_count_antes_sinal", "count_enable_antes_sinal")
    assert _tem("fail_count_enable_duplo", "count_enable_duplo")
    assert _tem("fail_read_sem_enable", "read_sem_count_enable")
    assert _tem("fail_event_sem_count", "event_enable_sem_count")
    assert _tem("fail_signal_disable_com_count",
                "signal_disable_com_count_on")
    assert _tem("fail_count_disable_com_evento",
                "count_disable_com_evento_on")
    assert _tem("fail_disable_sem_enable", "count_disable_sem_enable")

def test_allowlist_e_duplicados():
    assert _tem("fail_funcao_desconhecida", "funcao_desconhecida")
    assert _tem("fail_acao_sinapse_desconhecida",
                "acao_sinapse_desconhecida")
    assert _tem("fail_canal_duplicado", "canal_duplicado")
    assert _tem("fail_campo_desconhecido", "campo_desconhecido")
    assert _tem("fail_cleanup_nao_lifo", "cleanup_nao_lifo")

def test_plano_invalido_fail_closed():
    assert validar_plano(None) and validar_plano({}) and \
        validar_plano({"meta": {}})

def test_doc_declara_travas():
    doc = (RAIZ / "docs/swarm/w10-73-counter10.md").read_text()
    for termo in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                  "presenca: null", "nunca executados"):
        assert termo in doc


import unittest as _unittest


class TestCounter10(_unittest.TestCase):
    pass


for _nome, _fn in list(globals().items()):
    if _nome.startswith("test_") and callable(_fn):
        setattr(TestCounter10, _nome, lambda self, f=_fn: f())

if __name__ == "__main__":
    _unittest.main()
