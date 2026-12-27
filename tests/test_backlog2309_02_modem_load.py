import copy
import tempfile
import unittest
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/backlog2309-02-modem"
sys.path.insert(0, str(LANE))
from modem_load_checker import check  # noqa: E402

FIX = LANE / "fixtures"
PASS = sorted(FIX.glob("pass_*.json"))
FAIL = sorted(FIX.glob("fail_*.json"))


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def test_fixtures():
    assert len(PASS) == 2 and len(FAIL) == 14
    for p in PASS:
        assert check(load(p)) == [], p.name
    for p in FAIL:
        assert check(load(p)), p.name


def test_zero_primary_modem():
    m = load(PASS[0])
    modem = [e for e in m["load_order"]
             if e["name"] in ("ccci_core", "ccif_transport")]
    assert sum(e["primary"] is True for e in modem) == 0
    assert all(e["position"] != 0 and e["load"] == "never"
               for e in modem)


def test_mutations_fail_closed():
    base = load(PASS[0])
    for mutate in (
            lambda m: m.update(extra=1),
            lambda m: m.pop("gate"),
            lambda m: m["load_order"][2].update(position=True),
            lambda m: m["gate"].update(max_attempts=False),
            lambda m: m["load_order"].append(
                copy.deepcopy(m["load_order"][3])),
            lambda m: m.update(proposal_id="real-1234"),
    ):
        m = copy.deepcopy(base)
        mutate(m)
        assert check(m)
    assert check(None) and check([]) and check("x")


def test_cli_codes(tmp_path):
    cli = [sys.executable, str(LANE / "modem_load_checker.py")]
    assert subprocess.run(cli + [str(PASS[0])]).returncode == 0
    assert subprocess.run(cli + [str(FAIL[0])]).returncode == 1
    assert subprocess.run(cli + [str(tmp_path / "no.json")]).returncode == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    assert subprocess.run(cli + [str(bad)]).returncode == 2


class ModemLoadTest(unittest.TestCase):
    def test_fixtures(self):
        test_fixtures()

    def test_zero_primary_modem(self):
        test_zero_primary_modem()

    def test_mutations_fail_closed(self):
        test_mutations_fail_closed()

    def test_cli_codes(self):
        with tempfile.TemporaryDirectory() as td:
            test_cli_codes(Path(td))


if __name__ == "__main__":
    unittest.main()
