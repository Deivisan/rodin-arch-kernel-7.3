"""Security/keys fail-closed, rodin MT6899 7.3 (lane1913/1899).

NAO-FLASHABLE, HW=0. KEYS so entrava via select do FS_ENCRYPTION
(invisivel, sem pin); TRUSTED_KEYS selaria com TPM/TEE que o rodin
nao tem, PF_KEY (NET_KEY) e deprecated (XFRM_USER e o caminho
mantido) e NETFILTER_XT_MATCH_BPF e match cBPF legado -- os dois
ultimos estavam =y no defconfig/seed. Pin exato nos 3 espelhos
(defconfig, seed-off, fragmento rodin-73-security-keys) + checker
no caminho executado do mini-build.sh logo apos o audio. Sem skip:
arquivo ausente/vazio, pin apagado/duplicado ou fragmento religando
= FAIL (checker fail-closed, nunca Skipped).
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ON = ("KEYS", "FS_ENCRYPTION", "XFRM_USER")
OFF = ("TRUSTED_KEYS", "ENCRYPTED_KEYS", "PERSISTENT_KEYRINGS",
       "BIG_KEYS", "KEY_DH_OPERATIONS", "NET_KEY", "NET_KEY_MIGRATE",
       "NETFILTER_XT_MATCH_BPF")
MIRRORS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config",
           "arch/arm64/configs/rodin-73-security-keys.config")
CHECKER = "scripts/check-rodin-security-keys-disabled.py"


def run_checker(root):
    return subprocess.run(
        [sys.executable, str(root / CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=60)


class TestSecurityKeys(unittest.TestCase):
    def test_pins_exatos_3_espelhos(self):
        for rel in MIRRORS:
            lines = (ROOT / rel).read_text().splitlines()
            for sym in ON:
                self.assertEqual(lines.count(f"CONFIG_{sym}=y"), 1,
                                 f"{rel} {sym}")
            for sym in OFF:
                self.assertEqual(
                    lines.count(f"# CONFIG_{sym} is not set"), 1,
                    f"{rel} {sym}")
                self.assertNotIn(f"CONFIG_{sym}=y", lines)
                self.assertNotIn(f"CONFIG_{sym}=m", lines)

    def test_checker_no_mini_build_apos_audio(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        audio = 'check-rodin-audio-afe-disabled.py" --root "$ROOT"'
        keys = 'check-rodin-security-keys-disabled.py" --root "$ROOT"'
        self.assertIn(audio, mini)
        self.assertIn(keys, mini)
        self.assertLess(mini.index(audio), mini.index(keys))
        # Anti-Skipped/fail-open: checker sem skip, sem || true.
        checker = (ROOT / CHECKER).read_text()
        self.assertNotIn("skipTest", checker)
        self.assertNotIn("SkipTest", checker)
        self.assertNotIn("|| true", mini[mini.index(keys):][:200])

    def test_checker_passa_na_arvore_real(self):
        r = run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("security-keys OK", r.stdout)

    def test_mutacoes_reprovam_sem_skip(self):
        # Copia minima dos 3 espelhos + checker; cada mutacao = FAIL.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            for rel in MIRRORS + (CHECKER,):
                dst = root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / rel, dst)
            self.assertEqual(run_checker(root).returncode, 0)
            frag = root / MIRRORS[2]
            good = frag.read_text()
            mutations = [
                # pin OFF apagado / religado / duplicado
                good.replace("# CONFIG_TRUSTED_KEYS is not set\n", ""),
                good.replace("# CONFIG_NET_KEY is not set",
                             "CONFIG_NET_KEY=y"),
                good + "# CONFIG_BIG_KEYS is not set\n",
                # pin ON apagado / rebaixado
                good.replace("CONFIG_KEYS=y\n", ""),
                good.replace("CONFIG_KEYS=y", "CONFIG_KEYS=m"),
                # fragmento estranho religando OFF / derrubando ON
                None, None,
            ]
            for i, mut in enumerate(mutations):
                if mut is not None:
                    frag.write_text(mut)
                else:
                    frag.write_text(good)
                    extra = root / "arch/arm64/configs" / \
                        "rodin-73-mutacao.config"
                    extra.write_text(
                        "CONFIG_ENCRYPTED_KEYS=y\n" if i == 5
                        else "# CONFIG_FS_ENCRYPTION is not set\n")
                r = run_checker(root)
                self.assertNotEqual(r.returncode, 0, f"mutacao {i}")
                self.assertIn("FAIL", r.stderr)
                extra = root / "arch/arm64/configs" / \
                    "rodin-73-mutacao.config"
                if extra.exists():
                    extra.unlink()
            # Arquivo ausente = FAIL, nunca skip.
            frag.write_text(good)
            (root / MIRRORS[1]).unlink()
            r = run_checker(root)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("ausente/vazio", r.stderr)


if __name__ == "__main__":
    unittest.main()
