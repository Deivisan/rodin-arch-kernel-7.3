#!/usr/bin/env python3
"""Gate pre-voo slot/PSCI/Volume+ (check_slot_psci_prevoo.py).

noite-0650 lane06: checker era orfao por --bundle obrigatorio sem
fixture/teste (arg-obrigatorio na baseline), nao por FAIL: bundle
honesto PASS_LEITURA, mutantes BLOCKED. Somente leitura/offline:
nunca fastboot/adb/flash/reboot/slot; authorizes=False, hw=0 sempre.
NAO-FLASHABLE.
"""
import copy, importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check_slot_psci_prevoo.py"
spec = importlib.util.spec_from_file_location(
    "check_slot_psci_prevoo", CHECKER)
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

HONESTO = {
    "getvar": ("(bootloader) current-slot: a\n"
               "(bootloader) slot-count: 2\n"
               "slot-retry-count:a: 3\nslot-unbootable:a: no\n"
               "slot-successful:a: yes\n"
               "slot-retry-count:b: 3\nslot-unbootable:b: no\n"
               "slot-successful:b: yes\n"),
    "cmdline": ("console=tty0 rodin.psci_reject_backoff=1 "
                "androidboot.slot_suffix=_a"),
    "bootconfig": 'androidboot.slot_suffix = "_a"',
    "volume_mais": {"gesto": "volume_plus", "comprovado": True,
                    "ok_dono_explicito": True, "alterou_slot_b": False,
                    "retorno_normal": True, "modo": "full+dual",
                    "tag_full": "full-1", "tag_dual": "dual-1",
                    "prontidao": "ok",
                    "metodo": "fastboot reboot + segurar Volume Up"},
}

def mutado(fn):
    b = copy.deepcopy(HONESTO)
    fn(b)
    return b

MUTANTES = [
    ("retry0-unbootable-523", lambda b: b.update(getvar=b["getvar"]
        .replace("slot-retry-count:a: 3", "slot-retry-count:a: 0")
        .replace("slot-unbootable:a: no", "slot-unbootable:a: yes"))),
    ("retry1-margem-523", lambda b: b.update(getvar=b["getvar"]
        .replace("slot-retry-count:a: 3", "slot-retry-count:a: 1"))),
    ("current-slot-b-fallback", lambda b: b.update(getvar=b["getvar"]
        .replace("current-slot: a", "current-slot: b"))),
    ("psci-so-na-imagem-522", lambda b: (b.update(
        cmdline="console=tty0 androidboot.slot_suffix=_a"),
        b.update(param_na_imagem=True))),
    ("psci-valor-0", lambda b: b.update(cmdline=b["cmdline"]
        .replace("rodin.psci_reject_backoff=1",
                 "rodin.psci_reject_backoff=0"))),
    ("psci-duplicado", lambda b: b.update(
        cmdline=b["cmdline"] + " rodin.psci_reject_backoff=1")),
    ("slot-suffix-conflita", lambda b: b.update(
        bootconfig='androidboot.slot_suffix = "_b"')),
    ("sem-recibo-volume-598", lambda b: b.pop("volume_mais")),
    ("volume-alterou-b", lambda b: b["volume_mais"].update(
        alterou_slot_b=True)),
    ("metodo-recovery-proibido", lambda b: b["volume_mais"].update(
        metodo="fastboot reboot recovery")),
    ("token-escrita-no-dump", lambda b: b.update(
        getvar=b["getvar"] + "fastboot flash boot boot.img\n")),
    ("bundle-vazio", lambda b: b.clear()),
]

class SlotPsciPrevoo(unittest.TestCase):
    def test_honesto_pass_leitura_sem_autorizar(self):
        r = mod.auditar(copy.deepcopy(HONESTO))
        self.assertEqual(r["veredito"], "PASS_LEITURA", r)
        self.assertEqual(r["violacoes"], [])
        self.assertFalse(r["authorizes"])
        self.assertEqual(r["hw"], 0)

    def test_mutantes_blocked(self):
        for nome, fn in MUTANTES:
            r = mod.auditar(mutado(fn))
            self.assertEqual(r["veredito"], "BLOCKED", f"{nome}: {r}")
            self.assertTrue(r["violacoes"], nome)
            self.assertFalse(r["authorizes"], nome)

    def test_cli_bundle_honesto_rc0_mutante_rc3(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bundle.json"
            p.write_text(json.dumps(HONESTO))
            r = subprocess.run([sys.executable, "-B", str(CHECKER),
                                "--bundle", str(p)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('"authorizes": false', r.stdout)
            p.write_text(json.dumps(mutado(MUTANTES[0][1])))
            r = subprocess.run([sys.executable, "-B", str(CHECKER),
                                "--bundle", str(p)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
            self.assertIn("BLOCKED", r.stdout)

    def test_cli_sem_bundle_fail_closed(self):
        r = subprocess.run([sys.executable, "-B", str(CHECKER)],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)

if __name__ == "__main__":
    unittest.main()
