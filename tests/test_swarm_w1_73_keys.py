"""Testes w1-73-keys (>=12): checker fail-closed, NAO-FLASHABLE/HW0."""
import copy, importlib.util, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "checker", ROOT / "lab/swarm/w1-73-keys/checker.py")
checker = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(checker)
BASE = json.loads((ROOT / "lab/swarm/w1-73-keys/spec.json").read_text())

def mut(fn):
    s = copy.deepcopy(BASE); fn(s); return checker.validar(s)

def test_spec_valida_passa(): assert checker.validar(BASE) == []
def test_lane_errada_falha(): assert mut(lambda s: s.update(lane="x"))
def test_flashable_falha(): assert mut(lambda s: s.update(nao_flashable=False))
def test_hw_falha(): assert mut(lambda s: s.update(hw="HW1"))
def test_authorizes_true_falha(): assert mut(lambda s: s.update(authorizes=True))
def test_authorized_aninhado_falha():
    assert mut(lambda s: s["teclas"][0].update(wakeup_authorized=True))
def test_gpio_inventado_falha():
    assert mut(lambda s: s["identidade_desenho"].update(gpio_volume_up=123))
def test_polaridade_inventada_falha():
    assert mut(lambda s: s["identidade_desenho"].update(active_low=True))
def test_debounce_inventado_falha():
    assert mut(lambda s: s["identidade_desenho"].update(debounce_ms=20))
def test_keycode_trocado_falha():
    assert mut(lambda s: s["identidade_desenho"]["keycodes"].update(power="KEY_VOLUMEUP"))
def test_wakeup_source_falha():
    assert mut(lambda s: s["identidade_desenho"].update(wakeup_source=True))
def test_dts_aplicado_falha():
    assert mut(lambda s: s["identidade_desenho"].update(dts_aplicado=True))
def test_heranca_como_prova_falha():
    assert mut(lambda s: s["realidade_herdada"].update(heranca_como_prova_73=True))
def test_gate_aprovado_falha():
    assert mut(lambda s: s["gates"][0].update(estado="aprovado"))
def test_celula_aprovada_falha():
    assert mut(lambda s: s["matriz_tecla_gate"]["power"]["dts-73-keys"].update(estado="A"))
def test_ordem_quebrada_falha():
    assert mut(lambda s: s.update(ordem_ativacao=list(reversed(s["ordem_ativacao"]))))
def test_teardown_errado_falha():
    assert mut(lambda s: s.update(ordem_teardown=s["ordem_ativacao"]))
def test_bound_falha(): assert mut(lambda s: s["teclas"][1].update(bound=True))
def test_evtest_alegado_falha():
    assert mut(lambda s: s["evidencia"].update(evtest_alegado=True))
def test_avaliar_nunca_autoriza():
    r = checker.avaliar_tecla(BASE, "power", gates_descritos=checker.GATES)
    assert r["authorizes"] is False and r["flash_authorized"] is False
def test_avaliar_desconhecida():
    assert checker.avaliar_tecla(BASE, "home")["authorizes"] is False
def test_spec_nao_dict_falha(): assert checker.validar([])
