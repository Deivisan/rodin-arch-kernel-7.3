import copy, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab/swarm/w1-73-spi"))
from checker import check
FX = ROOT / "lab/swarm/w1-73-spi/fixtures"
matriz = json.loads((ROOT / "lab/swarm/w1-73-spi/matriz.json").read_text())

def test_matriz_pass(): assert check(matriz) == []
def test_fixture_valida_pass():
    assert check(json.loads((FX / "01-valida.json").read_text())) == []
def test_fixtures_fail_ao_menos_12():
    fails = sorted(p for p in FX.glob("*.json") if not p.name.startswith("01-"))
    assert len(fails) >= 12
    for p in fails:
        assert check(json.loads(p.read_text())), p.name
def test_flip_spi1(): 
    d = copy.deepcopy(matriz); d["controllers"][0]["status"] = "okay"; assert check(d)
def test_flip_spi3():
    d = copy.deepcopy(matriz); d["controllers"][1]["status"] = "okay"; assert check(d)
def test_dono_spi3_chutado():
    d = copy.deepcopy(matriz); d["spi3_conflict"]["owner"] = "ese"; assert check(d)
def test_ese_no_ensaio():
    d = copy.deepcopy(matriz); d["clients"][2]["in_ensaio"] = True; assert check(d)
def test_fingerprint_no_ensaio():
    d = copy.deepcopy(matriz); d["clients"][1]["in_ensaio"] = True; assert check(d)
def test_authorizes_true():
    d = copy.deepcopy(matriz); d["authorizes"] = True; assert check(d)
def test_hw_nao_zero():
    d = copy.deepcopy(matriz); d["hw"] = 1; assert check(d)
def test_hw_bool_rejeitado():
    d = copy.deepcopy(matriz); d["hw"] = False; assert check(d)
def test_nao_flashable_false():
    d = copy.deepcopy(matriz); d["nao_flashable"] = False; assert check(d)
def test_campo_extra():
    d = copy.deepcopy(matriz); d["extra"] = 1; assert check(d)
def test_campo_ausente():
    d = copy.deepcopy(matriz); del d["blockers"]; assert check(d)
def test_blocker_removido():
    d = copy.deepcopy(matriz); d["blockers"] = d["blockers"][:-1]; assert check(d)
def test_gate_executado():
    d = copy.deepcopy(matriz); d["gates"][0]["executed"] = True; assert check(d)
def test_gate_fora_de_ordem():
    d = copy.deepcopy(matriz); d["gates"] = d["gates"][::-1]; assert check(d)
def test_controlador_duplicado():
    d = copy.deepcopy(matriz)
    d["controllers"][1] = copy.deepcopy(d["controllers"][0]); assert check(d)
def test_irq_errada():
    d = copy.deepcopy(matriz); d["controllers"][0]["irq"] = 752; assert check(d)
def test_entrada_malformada():
    for bad in (None, [], "okay", 0, {"lane": "w1-73-spi"}):
        assert check(bad)
