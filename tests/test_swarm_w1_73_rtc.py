"""Testes fail-closed w1-73-rtc: >=12 negativos + PASS base (offline)."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w1-73-rtc"
spec = importlib.util.spec_from_file_location("check_rtc", LAB / "check_rtc.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def bundle_mutado(nome):
    mut = json.loads((LAB / "fixtures" / f"{nome}.json").read_text())
    return mod.apply_mutation(mod.load_bundle(), mut)


def test_pass_base_no_go():
    assert mod.check(mod.load_bundle()) == []


def test_cli_pass_rc0():
    r = subprocess.run([sys.executable, str(LAB / "check_rtc.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "NAO-FLASHABLE" in r.stdout


def test_cli_fixture_inexistente_rc2():
    r = subprocess.run([sys.executable, str(LAB / "check_rtc.py"),
                        "--fixture", str(LAB / "fixtures/nao-existe.json")],
                       capture_output=True, text=True)
    assert r.returncode == 2


def test_cli_args_desconhecidos_rc2():
    r = subprocess.run([sys.executable, str(LAB / "check_rtc.py"), "--go"],
                       capture_output=True, text=True)
    assert r.returncode == 2


NEGATIVOS = [
    "flashable-true", "autoriza-escrita-string-false", "autoriza-flash-true",
    "prova-hw-bool", "prova-hw-um", "rotulo-removido", "veredito-go",
    "lane-66", "chave-desconhecida", "ancora-base-alterada",
    "ancora-irq-alterada", "ancora-compatible-trocado", "ancora-prova73-true",
    "escrita-permitida", "operacao-observada-hw", "feb29-nao-bissexto",
    "mes-13", "seg-60-leap-inventado", "epoch-divergente", "epoch-bool",
    "alarme-passado", "alarme-igual-agora", "drift-acima-teto",
    "drift-negativo-abaixo-teto", "gate-removido", "celula-fecha-gate",
    "celula-removida", "limite-inventado", "limite-provado-sem-valor",
]


def test_negativos_fail_closed():
    assert len(NEGATIVOS) >= 12
    for nome in NEGATIVOS:
        assert mod.check(bundle_mutado(nome)) != [], nome


def test_cli_negativo_rc1():
    r = subprocess.run([sys.executable, str(LAB / "check_rtc.py"),
                        "--fixture", str(LAB / "fixtures/flashable-true.json")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and r.stdout.startswith("FAIL")


def test_calendario_bissexto():
    base = {"ano": 2024, "mes": 2, "dia": 29, "hora": 0, "min": 0, "seg": 0}
    assert mod.epoch_de(base) is not None
    assert mod.epoch_de({**base, "ano": 2026}) is None
    assert mod.epoch_de({**base, "ano": 2100}) is None  # fora da faixa
    assert mod.epoch_de({**base, "dia": True}) is None  # bool != int
    assert mod.epoch_de({**base, "hora": 24}) is None
    assert mod.epoch_de({}) is None
    assert mod.epoch_de(None) is None


def test_matriz_12x5_tudo_ausente():
    mz = mod.load_bundle()["matriz"]
    assert len(mz["gates"]) == 12 and len(mz["celulas"]) == 60
    assert all(c["status"] == "ausente" and c["fecha_gate"] is False
               for c in mz["celulas"])


def test_bundle_vazio_e_tipo_errado():
    assert mod.check({}) != []
    assert mod.check(None) != []
    assert mod.check({"contrato": {}, "matriz": {}, "limites": {}}) != []
