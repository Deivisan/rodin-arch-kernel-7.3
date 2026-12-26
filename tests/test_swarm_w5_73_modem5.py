"""Testes w5-73-modem5: cadeia de custodia de evidencias, fail-closed."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w5-73-modem5"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("modem5_checker")
matrix = _load("modem5_matrix")


def _pass():
    case = json.loads((LANE / "fixtures/pass-completo.json")
                      .read_text(encoding="utf-8"))
    return case["manifest"]


def test_fixtures_quantidade_e_veredito():
    assert len(FIXTURES) >= 24
    fails = [p for p in FIXTURES if p.name.startswith("fail-")]
    assert len(fails) >= 12
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        errs = checker.check(case["manifest"])
        assert (errs == []) == (case["expect"] == "pass"), (path.name, errs)


def test_matriz_sem_sobreposicao_perigosa():
    assert not (matrix.ALLOWED_ON_TAMPER & matrix.FORBIDDEN_ACTIONS)
    assert not (matrix.ALLOWED_INCLUDE & matrix.FORBIDDEN_INCLUDE)
    assert not (set(matrix.KIND_SOURCE_LANES) & matrix.FORBIDDEN_KINDS)
    assert matrix.REQUIRED_ROLES <= matrix.APPROVAL_ROLES
    assert "nvram_guardian" in matrix.REQUIRED_ROLES
    assert matrix.SUBSTANTIVE_KINDS <= set(matrix.KIND_SOURCE_LANES)


def test_cadeia_recomputa_e_head_eh_ultima():
    m = _pass()
    prev = matrix.GENESIS_DIGEST
    for e in m["entries"]:
        assert e["prev_digest"] == prev
        assert e["entry_digest"] == checker.entry_digest(
            e["seq"], e["kind"], e["source_lane"],
            e["prev_digest"], e["payload_digest"])
        prev = e["entry_digest"]
    assert all(a["bound_head_digest"] == prev
               for a in m["quorum"]["approvals"])


def test_troca_de_payload_quebra():
    m = _pass()
    m["entries"][1]["payload_digest"] = "a" * 64
    assert checker.check(m)


def test_remocao_e_reordenacao_quebram():
    m = _pass(); del m["entries"][2]
    assert checker.check(m)
    m = _pass()
    m["entries"][1], m["entries"][2] = m["entries"][2], m["entries"][1]
    assert checker.check(m)


def test_recalculo_malicioso_sem_quorum_quebra():
    # Atacante troca payload e recalcula a cadeia inteira: o head muda
    # e o quorum antigo passa a aprovar outro head.
    m = _pass()
    m["entries"][1]["payload_digest"] = "b" * 64
    prev = matrix.GENESIS_DIGEST
    for e in m["entries"]:
        e["prev_digest"] = prev
        e["entry_digest"] = checker.entry_digest(
            e["seq"], e["kind"], e["source_lane"], prev, e["payload_digest"])
        prev = e["entry_digest"]
    assert checker.check(m)


def test_quorum_papeis_e_limite():
    m = _pass(); m["quorum"]["approvals"] = m["quorum"]["approvals"][:1]
    assert checker.check(m)
    m = _pass()
    m["quorum"]["approvals"][1]["role"] = "operator"
    assert checker.check(m)  # sem nvram_guardian / digest nao recomputa
    m = _pass(); m["quorum"]["required_approvals"] = 3
    assert checker.check(m)  # so 2 aprovacoes


def test_frescura_limite_exato():
    m = _pass()
    m["bundle"]["age_s"] = m["bundle"]["valid_for_s"] - 1
    assert checker.check(m) == []
    m["bundle"]["age_s"] += 1
    assert checker.check(m)


def test_revogacao_head_e_epoca():
    m = _pass()
    m["revocation"]["revoked_digests"] = [m["entries"][-1]["entry_digest"]]
    assert checker.check(m)
    m = _pass(); m["revocation"]["revocation_epoch"] -= 1
    assert checker.check(m)


def test_nvram_sagrada_e_autorizacoes():
    for key, val in [("nvram_mode", "rw"), ("sacred_write", True),
                     ("contains_raw", 0), ("contains_identity", True)]:
        m = _pass(); m["bundle"][key] = val
        assert checker.check(m), key
    for key in ("flashable", "authorizes_flash", "authorizes_write",
                "authorizes_reset", "authorizes_power"):
        for val in (True, 0, "false"):
            m = _pass(); m[key] = val
            assert checker.check(m), (key, val)


def test_fonte_por_kind():
    m = _pass(); m["entries"][3]["source_lane"] = "w3-73-modem3"
    assert checker.check(m)  # comparison so nasce na w4


def test_fail_closed_tipos_e_ausencias():
    assert checker.check(None)
    assert checker.check([])
    assert checker.check({})
    assert checker.check({"schema": "w5-73-modem5/v1"})
    m = _pass(); m["entries"] = {"seq": 0}
    assert checker.check(m)
    m = _pass(); m["bundle"]["age_s"] = True
    assert checker.check(m)
    m = _pass(); del m["quorum"]
    assert checker.check(m)
    m = _pass(); m["entries"][0]["seq"] = False
    assert checker.check(m)


def test_chave_proibida_profunda():
    m = _pass(); m["quorum"]["approvals"][0]["reviewer_name"] = "x"
    assert checker.check(m)
    m = _pass(); m["retention"]["include"] = ["chain", "quorum", "chain"]
    assert checker.check(m)


def test_disposicao_sem_auto_acao():
    for key, val in [("on_tamper", "accept_anyway"),
                     ("auto_action", "auto_reset"),
                     ("max_auto_resets", False), ("max_auto_resets", 1),
                     ("wake_lock", True), ("power_vote", True)]:
        m = _pass(); m["disposition"][key] = val
        assert checker.check(m), (key, val)


def test_cli_pass_fail_e_ilegivel(tmp_path):
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(_pass()), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{nao-json", encoding="utf-8")
    run = lambda p: subprocess.run(  # noqa: E731
        [sys.executable, str(LANE / "modem5_checker.py"), str(p)],
        capture_output=True, text=True)
    assert run(good).returncode == 0
    assert run(bad).returncode == 2
    assert run(tmp_path / "ausente.json").returncode == 2
    m = _pass(); m["flashable"] = True
    good.write_text(json.dumps(m), encoding="utf-8")
    assert run(good).returncode == 1


def test_mutacao_em_copia_nao_vaza():
    base = _pass()
    m = copy.deepcopy(base); m["entries"][0]["kind"] = "raw_dump"
    assert checker.check(m)
    assert checker.check(base) == []
