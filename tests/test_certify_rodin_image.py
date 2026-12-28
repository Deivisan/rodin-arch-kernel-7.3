"""Testes host do certificador de Image rodin 7.3 (NAO-FLASHABLE, HW=0).

Artefatos sinteticos: Image arm64 minimo (magic+header+banner),
System.map com os simbolos clk/pinctrl e .config resolvido. Cada
negativo prova fail-closed: rc!=0, sem IMAGE_CERT_OK, sem cert-out.
Prova de build real e do mini-build/local build machine; aqui e o contrato.
"""
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts/ci/certify-rodin-image.py"

CONFIG_OK = """\
CONFIG_ARCH_MEDIATEK=y
CONFIG_PINCTRL=y
CONFIG_COMMON_CLK_MEDIATEK=y
CONFIG_COMMON_CLK_MT6899=y
CONFIG_PINCTRL_MT6899=y
CONFIG_MODULES=y
"""
MAP_OK = """\
ffff800080000000 T _text
ffff800080100000 t clk_mt6899_top_probe
ffff800080101000 t clk_mt6899_apmixed_probe
ffff800080102000 t mt6899_pinctrl_probe
ffff800081000000 d clk_mt6899_drv
ffff800081001000 d clk_mt6899_apmixed_drv
ffff800081002000 d mt6899_pinctrl_driver
"""


def make_image(size=8192, banner=b"Linux version 7.3.11-rodin (test)"):
    img = bytearray(size)
    img[16:24] = (size + 4096).to_bytes(8, "little")  # image_size
    img[56:60] = b"ARM\x64"
    img[1024:1024 + len(banner)] = banner
    return bytes(img)


class CertCase(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.out = pathlib.Path(self.td.name)
        (self.out / "arch/arm64/boot").mkdir(parents=True)
        self.image = self.out / "arch/arm64/boot/Image"
        self.smap = self.out / "System.map"
        self.config = self.out / ".config"
        self.cert = self.out / "image-cert.json"
        self.image.write_bytes(make_image())
        self.smap.write_text(MAP_OK)
        self.config.write_text(CONFIG_OK)

    def run_cert(self, *extra, build_rc="0"):
        cmd = [sys.executable, str(SCRIPT),
               "--image", str(self.image),
               "--system-map", str(self.smap),
               "--config", str(self.config),
               "--out-dir", str(self.out),
               "--build-rc", build_rc,
               "--min-image-bytes", "4096",
               "--cert-out", str(self.cert), *extra]
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=30)

    def assert_pass(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("IMAGE_CERT_OK NAO-FLASHABLE HW=0", r.stdout)
        self.assertIn("clk/pinctrl=built-in", r.stdout)

    def assert_fail(self, r, needle=None):
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("IMAGE_CERT_OK", r.stdout)
        self.assertIn("IMAGE_CERT_FAIL", r.stderr)
        if needle:
            self.assertIn(needle, r.stderr)
        self.assertFalse(self.cert.exists(),
                         "FAIL nao pode deixar cert PASS")


class TestPass(CertCase):
    def test_ok_record_mode(self):
        r = self.run_cert("--expect-linux-version", "7.3")
        self.assert_pass(r)
        rec = json.loads(self.cert.read_text())
        self.assertEqual(rec["status"], "PASS")
        self.assertIs(rec["nao_flashable"], True)
        self.assertEqual(rec["hw"], 0)
        self.assertEqual(rec["build_rc"], 0)
        self.assertIs(rec["anchored"], False)
        self.assertEqual(rec["sha256"]["image"], hashlib.sha256(
            self.image.read_bytes()).hexdigest())
        self.assertEqual(rec["config"]["CONFIG_PINCTRL_MT6899"], "y")
        self.assertIn("mt6899_pinctrl_probe", rec["symbols"])

    def test_ok_anchored_expect_sha(self):
        digest = hashlib.sha256(self.image.read_bytes()).hexdigest()
        r = self.run_cert("--expect-image-sha256", digest)
        self.assert_pass(r)
        self.assertIn("anchored=true", r.stdout)

    def test_ok_verify_cert_roundtrip(self):
        self.assert_pass(self.run_cert())
        saved = self.out / "saved-cert.json"
        saved.write_bytes(self.cert.read_bytes())
        self.assert_pass(self.run_cert("--verify-cert", str(saved)))

    def test_ok_sha256sums_completo(self):
        lines = []
        for p in (self.image, self.smap, self.config):
            lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}"
                         f"  {p.name}")
        manifest = self.out / "SHA256SUMS"
        manifest.write_text("\n".join(lines) + "\n")
        self.assert_pass(self.run_cert("--sha256sums", str(manifest)))

    def test_ok_modules_builtin_presente(self):
        (self.out / "modules.builtin").write_text(
            "kernel/drivers/clk/mediatek/clk-mt6899.ko\n"
            "kernel/drivers/clk/mediatek/clk-mt6899-apmixedsys.ko\n"
            "kernel/drivers/pinctrl/mediatek/pinctrl-mt6899.ko\n")
        self.assert_pass(self.run_cert(
            "--require-modules-builtin"))


class TestFailClosed(CertCase):
    def test_build_rc_nonzero(self):
        self.assert_fail(self.run_cert(build_rc="2"), "build-rc=2")

    def test_build_rc_ausente_e_uso(self):
        r = subprocess.run(
            [sys.executable, str(SCRIPT), "--image", str(self.image),
             "--system-map", str(self.smap),
             "--config", str(self.config)],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("IMAGE_CERT_OK", r.stdout)

    def test_image_magic_errado(self):
        img = bytearray(make_image())
        img[56:60] = b"XXXX"
        self.image.write_bytes(bytes(img))
        self.assert_fail(self.run_cert(), "magic")

    def test_image_truncado_sem_banner(self):
        self.image.write_bytes(make_image(banner=b""))
        self.assert_fail(self.run_cert(), "Linux version")

    def test_image_versao_errada(self):
        self.assert_fail(
            self.run_cert("--expect-linux-version", "6.6"), "banner")

    def test_image_symlink_recusado(self):
        real = self.out / "Image.real"
        real.write_bytes(make_image())
        self.image.unlink()
        self.image.symlink_to(real)
        self.assert_fail(self.run_cert(), "symlink")

    def test_config_modulo_m(self):
        self.config.write_text(CONFIG_OK.replace(
            "CONFIG_PINCTRL_MT6899=y", "CONFIG_PINCTRL_MT6899=m"))
        self.assert_fail(self.run_cert(), "CONFIG_PINCTRL_MT6899=m")

    def test_config_not_set_e_ausente(self):
        self.config.write_text(CONFIG_OK.replace(
            "CONFIG_COMMON_CLK_MT6899=y",
            "# CONFIG_COMMON_CLK_MT6899 is not set"))
        self.assert_fail(self.run_cert(), "COMMON_CLK_MT6899=n")
        self.config.write_text(CONFIG_OK.replace(
            "CONFIG_COMMON_CLK_MEDIATEK=y\n", ""))
        self.assert_fail(self.run_cert(), "COMMON_CLK_MEDIATEK")

    def test_config_duplicado(self):
        self.config.write_text(CONFIG_OK + "CONFIG_PINCTRL_MT6899=y\n")
        self.assert_fail(self.run_cert(), "duplicado")

    def test_system_map_sem_pinctrl(self):
        self.smap.write_text(MAP_OK.replace(
            "ffff800080102000 t mt6899_pinctrl_probe\n", ""))
        self.assert_fail(self.run_cert(), "mt6899_pinctrl_probe")

    def test_system_map_clone_nao_conta(self):
        self.smap.write_text(MAP_OK.replace(
            "clk_mt6899_top_probe", "clk_mt6899_top_probe.isra.0"))
        self.assert_fail(self.run_cert(), "clk_mt6899_top_probe")

    def test_system_map_tipo_errado_e_addr_baixo(self):
        self.smap.write_text(MAP_OK.replace(
            "ffff800080102000 t mt6899_pinctrl_probe",
            "ffff800080102000 d mt6899_pinctrl_probe"))
        self.assert_fail(self.run_cert(), "invalido")
        self.smap.write_text(MAP_OK.replace(
            "ffff800080102000 t mt6899_pinctrl_probe",
            "0000000000102000 t mt6899_pinctrl_probe"))
        self.assert_fail(self.run_cert(), "invalido")

    def test_system_map_linha_malformada(self):
        self.smap.write_text(MAP_OK + "isto nao e system.map\n")
        self.assert_fail(self.run_cert(), "malformada")

    def test_system_map_init_module(self):
        self.smap.write_text(
            MAP_OK + "ffff800080200000 T init_module\n")
        self.assert_fail(self.run_cert(), "init_module")

    def test_ko_presente(self):
        ko = self.out / "drivers/pinctrl/mediatek"
        ko.mkdir(parents=True)
        (ko / "pinctrl-mt6899.ko.zst").write_bytes(b"\x00")
        self.assert_fail(self.run_cert(), ".ko proibido")

    def test_modules_builtin_incompleto(self):
        (self.out / "modules.builtin").write_text(
            "kernel/drivers/clk/mediatek/clk-mt6899.ko\n")
        self.assert_fail(
            self.run_cert("--require-modules-builtin"),
            "modules.builtin")
        # sem a flag, modules.builtin parcial nao arma falso-FAIL
        self.assert_pass(self.run_cert())

    def test_sha_esperado_errado_e_malformado(self):
        self.assert_fail(self.run_cert(
            "--expect-image-sha256", "0" * 64), "sha256 image")
        self.assert_fail(self.run_cert(
            "--expect-image-sha256", "xyz"), "malformado")

    def test_sha256sums_parcial(self):
        manifest = self.out / "SHA256SUMS"
        manifest.write_text(
            f"{hashlib.sha256(self.image.read_bytes()).hexdigest()}"
            f"  Image\n")
        self.assert_fail(self.run_cert("--sha256sums", str(manifest)),
                         "nao cobre")

    def test_verify_cert_image_trocado(self):
        self.assert_pass(self.run_cert())
        saved = self.out / "saved-cert.json"
        saved.write_bytes(self.cert.read_bytes())
        img = bytearray(make_image())
        img[2048] = 0xFF  # mesmo tamanho/magic, sha diferente
        self.image.write_bytes(bytes(img))
        self.assert_fail(
            self.run_cert("--verify-cert", str(saved)), "trocou")

    def test_cert_stale_removido_em_fail(self):
        self.cert.write_text('{"status": "PASS"}\n')
        self.assert_fail(self.run_cert(build_rc="1"), "build-rc=1")

    def test_artefato_velho(self):
        old = time.time() - 7200
        os.utime(self.image, (old, old))
        self.assert_fail(self.run_cert("--max-age-seconds", "3600"),
                         "idade")

    def test_arquivo_ausente(self):
        self.smap.unlink()
        self.assert_fail(self.run_cert(), "system_map")


class TestIntegracaoRepo(unittest.TestCase):
    """Contrato com a base real (pula fora do repo, ex.: staging)."""

    def base(self):
        env = os.environ.get("RODIN_REPO_ROOT")
        return pathlib.Path(env) if env else ROOT

    def test_defconfig_e_mini_build_concordam(self):
        base = self.base()
        defconfig = base / "arch/arm64/configs/rodin_defconfig"
        mini = base / "scripts/ci/mini-build.sh"
        if not defconfig.exists() or not mini.exists():
            self.skipTest("fora do repo rodin (staging)")
        text = defconfig.read_text()
        self.assertIn("CONFIG_COMMON_CLK_MT6899=y", text)
        self.assertIn("CONFIG_PINCTRL_MT6899=y", text)
        mini_text = mini.read_text()
        for sym in ("clk_mt6899_top_probe", "clk_mt6899_apmixed_probe",
                    "mt6899_pinctrl_probe", "System.map"):
            self.assertIn(sym, mini_text)
        self.assertNotRegex(mini_text, r"\|\|\s*true")


if __name__ == "__main__":
    unittest.main()
