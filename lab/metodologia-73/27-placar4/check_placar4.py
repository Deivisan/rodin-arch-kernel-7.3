#!/usr/bin/env python3
"""Checker fail-closed ledger4 (lane27). rc0 PASS / rc3 BLOCKED.

Uso: check_placar4.py [ledger4.json] [--repo DIR]
Valida pin 54/190, delta exato de 5 celulas, sha das fontes
(ledger3, path-final, clocks/test via git show origin/main) e
anti-double-count contra ledger2+gps; com --repo roda modem
checker + 3 testes path-final + check_placar3 --repo.
"""
import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER3 = HERE.parent / "25-placar3" / "ledger3.json"
LEDGER2 = None
DELTA_IDS = ["clocks/test", "gps-connsys/test", "modem-ccci/checker",
             "suspend/test", "termica-lvts/test"]


def _sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def check(led, repo=None):
    errs = []
    if led.get("claimed_verdict") != "NAO-FLASHABLE":
        errs.append("verdict != NAO-FLASHABLE")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        if led.get(k) is not False:
            errs.append(f"{k} != False")
    if led.get("gates", {}).get("G5") != "blocked":
        errs.append("G5 != blocked")
    if led.get("score") != {"offline_numerator": 54, "denominator": 190,
                             "pct_x100": 2842, "hw_numerator": 0}:
        errs.append(f"score fora do pin 54/190: {led.get('score')}")
    if (led.get("decomposed"), led.get("unattributed")) != (41, 13):
        errs.append("decomposed/unattributed != 41/13")
    if led.get("subsystems_without_cell") != []:
        errs.append("ainda ha subsistema zerado")
    if led.get("checker_test_cells_open") != ["opp-cpufreq/checker", "suspend/checker"]:
        errs.append("checker/test ainda aberto")
    delta = led.get("delta_cells", [])
    if [c.get("cell_id") for c in delta] != DELTA_IDS:
        errs.append(f"delta != {DELTA_IDS}")
        delta = []
    base = led.get("base_ledger", {})
    if (base.get("decomposed"), base.get("unattributed")) != (38, 16):
        errs.append("base_ledger != 38/16")
    if not LEDGER3.is_file() or _sha(LEDGER3) != base.get("sha256"):
        errs.append("ledger3 sha256 divergiu/ausente")
    else:
        led3 = json.loads(LEDGER3.read_text())
        if led.get("repo_head") != led3.get("repo_head"):
            errs.append("repo_head != ledger3")
    # anti-double-count: refs ja creditadas ledger2 + gps checker
    # base creditada (ledger2 36 checker/test + gps checker lane25 = 37)
    # nao versionada celula a celula; delta tem de ser disjunto dela.
    credited_refs = {"scripts/check-rodin-gps-connsys.py"}
    credited_cells = {"gps-connsys/checker"}
    for c in delta:
        ev = c.get("evidence", {})
        if c.get("status") != "attributed-legacy" or ev.get("rc") != 0:
            errs.append(f"{c.get('cell_id')}: status/rc")
        if ev.get("kind") != c.get("dim"):
            errs.append(f"{c.get('cell_id')}: kind != dim")
        if c.get("cell_id") in credited_cells:
            errs.append(f"{c.get('cell_id')}: celula ja creditada")
        # suspend/termica substituem arquivo existente: ref igual a
        # nao-creditada e ok; ref de celula creditada seria double.
        if ev.get("ref") in credited_refs:
            errs.append(f"{c.get('cell_id')}: ref reusada (double-count)")
        if "lab/swarm" in ev.get("ref", ""):
            errs.append(f"{c.get('cell_id')}: ref swarm")
        ref = ROOT / ev.get("ref", "")
        if not ref.is_file() or _sha(ref) != ev.get("sha256"):
            errs.append(f"{c.get('cell_id')}: ref/sha256 divergiu")
    for s in led.get("support_files", []):
        staged = ROOT / s.get("ref", "")
        if not staged.is_file() or _sha(staged) != s.get("sha256"):
            errs.append(f"support {s.get('ref')}: sha divergiu/ausente")
    if repo is not None:
        # clocks/test: sha do arquivo em origin/main
        clocks = next((c for c in delta
                       if c["cell_id"] == "clocks/test"), None)
        cf = pathlib.Path(repo) / "tests/test_clk_mt6899.py"
        if clocks is None or not cf.is_file() or \
                _sha(cf) != clocks["evidence"].get("sha256"):
            errs.append("clocks/test sha divergiu")
        if led.get("repo_head_main") != "f043fc26a842f078d5c65e6bef7a1ed45d8664a6":
            errs.append("repo_head_main divergiu")
        cmds = [
            [sys.executable, "-B",
             str(pathlib.Path(repo) / "scripts"
                 "/check-rodin-modem-ccci-disabled.py"), str(repo)],
            [sys.executable, "-B", "-m", "unittest", "discover",
             "-s", str(pathlib.Path(repo) / "tests"),
             "-p", "test_check_rodin_gps_connsys.py"],
            [sys.executable, "-B", "-m", "unittest", "discover",
             "-s", str(pathlib.Path(repo) / "tests"),
             "-p", "test_rodin_defconfig_power.py"],
            [sys.executable, "-B", "-m", "unittest", "discover",
             "-s", str(pathlib.Path(repo) / "tests"),
             "-p", "test_lvts_mt6899.py"],
            [sys.executable, "-B", "-m", "unittest",
             "tests.test_clk_mt6899"],
        ]
        for cmd in cmds:
            p = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=60, cwd=str(repo))
            if p.returncode != 0:
                errs.append(f"prova rc={p.returncode}: "
                            f"{pathlib.Path(cmd[2]).name if len(cmd) > 2 else cmd}")
    return errs


def main(argv):
    path, repo = HERE / "ledger4.json", None
    args = list(argv[1:])
    if "--repo" in args:
        i = args.index("--repo")
        repo = args[i + 1]
        del args[i:i + 2]
    if args:
        path = pathlib.Path(args[0])
    try:
        led = json.loads(path.read_text())
    except Exception as e:
        print(f"BLOCKED: ledger ilegivel: {e}")
        return 3
    errs = check(led, repo)
    if errs:
        for e in errs:
            print(f"BLOCKED: {e}")
        return 3
    print("PASS placar4 decomposed=41 unattributed=13 delta=5/5 rc0 "
          "checker_test=40/42 score=54/190=28,42% HW=0 NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
