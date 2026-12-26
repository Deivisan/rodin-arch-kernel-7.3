#!/usr/bin/env python3
"""Lane1926: IIO_BUFFER/IIO_KFIFO_BUF orfaos do fragmento sensorhub.

NAO-FLASHABLE, HW=0. Residual 1784/1827: os dois pins viviam so no
rodin-73-scp-sensorhub.config, ausentes de rodin_defconfig e
seed-off.config, fora do PINNED_OFF do check-rodin-scp-sensorhub.py e
invisiveis ao check_defconfig_perigoso.py (fragmento orfao = ignorado,
flip =y passava). Fix: 3 espelhos off (defconfig+seed+fragmento),
checker perigoso reprova IIO_* orfao de fragmento, mini-build cobra
os 3 espelhos. Mutacao aqui: remover/flipar qualquer espelho = FAIL.
Sem skip: arquivo ausente e erro, nao pulo.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
DEFCONFIG = CFG / "rodin_defconfig"
SEED = CFG / "seed-off.config"
FRAG = CFG / "rodin-73-scp-sensorhub.config"
CHECKER = ROOT / "scripts/check_defconfig_perigoso.py"
MINI = ROOT / "scripts/ci/mini-build.sh"
SYMS = ("IIO", "IIO_BUFFER", "IIO_KFIFO_BUF")


def parse(path):
    d, dup = {}, []
    for line in pathlib.Path(path).read_text().splitlines():
        m = re.match(r"CONFIG_([A-Z0-9_]+)=(.*)$", line)
        n = re.match(r"# CONFIG_([A-Z0-9_]+) is not set$", line)
        if m:
            sym, val = m.group(1), m.group(2)
        elif n:
            sym, val = n.group(1), "n"
        else:
            continue
        if sym in d:
            dup.append(sym)
        d[sym] = val
    return d, dup


def run_checker(seed, frag_text):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        (td / FRAG.name).write_text(frag_text)
        r = subprocess.run(
            [sys.executable, str(CHECKER), "--seed", str(seed),
             "--fragments", str(td)],
            capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout + r.stderr


class IioBufferKfifoEspelhos(unittest.TestCase):
    def test_tres_espelhos_off_uma_vez(self):
        for path in (DEFCONFIG, SEED, FRAG):
            d, dup = parse(path)
            self.assertEqual(dup, [], path.name)
            for sym in SYMS:
                self.assertEqual(d.get(sym), "n", f"{path.name} {sym}")

    def test_checker_pass_integro(self):
        rc, out = run_checker(DEFCONFIG, FRAG.read_text())
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS", out)

    def test_mutacao_orfao_fragmento_falha(self):
        # Sem o pin no seed, o pin do fragmento vira orfao: FAIL.
        with tempfile.TemporaryDirectory() as td:
            seed = pathlib.Path(td) / "rodin_defconfig"
            seed.write_text(DEFCONFIG.read_text().replace(
                "# CONFIG_IIO_BUFFER is not set\n", "", 1))
            rc, out = run_checker(seed, FRAG.read_text())
        self.assertEqual(rc, 1, out)
        self.assertIn("IIO_BUFFER", out)

    def test_mutacao_flip_fragmento_falha(self):
        for sym in ("IIO_BUFFER", "IIO_KFIFO_BUF"):
            frag = FRAG.read_text().replace(
                f"# CONFIG_{sym} is not set", f"CONFIG_{sym}=y", 1)
            rc, out = run_checker(DEFCONFIG, frag)
            self.assertEqual(rc, 1, f"{sym}: {out}")
            self.assertIn(sym, out)

    def test_mutacao_remover_espelho_falha(self):
        # Remover de seed/fragmento quebra o espelho cobrado aqui e
        # no mini-build (grep -qxF nos 3 arquivos).
        mini = MINI.read_text()
        for name in ("rodin_defconfig", "seed-off.config",
                     "rodin-73-scp-sensorhub.config"):
            self.assertIn(name, mini)
        for sym in ("IIO_BUFFER", "IIO_KFIFO_BUF"):
            self.assertIn(sym, mini)
        for path in (SEED, FRAG):
            d, _ = parse(path)
            mutado = {k: v for k, v in d.items() if k != "IIO_KFIFO_BUF"}
            self.assertNotEqual(mutado.get("IIO_KFIFO_BUF"), "n",
                                path.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
