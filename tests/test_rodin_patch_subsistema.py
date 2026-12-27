#!/usr/bin/env python3
"""Teste + mutacao do checker patch->subsistema (criterio P5).

Mutacoes obrigatorias: remover o unico patch de um subsistema do
gate, ou trocar o tema dele para outro subsistema, TEM que dar FAIL
(rc=1) nomeando o subsistema. Secundario nao promove. Integridade
(series duplicada/ausente/sem Subject) reprova sem emitir PASS.
HW=0, NAO-FLASHABLE: so texto em tmp, nenhum patch aplicado.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

_CANDIDATOS = [
    os.environ.get("CHECKER_PATCH_SUBSISTEMA", ""),
    "scripts/check-rodin-patch-subsistema.py",          # layout do repo
    "check-rodin-patch-subsistema.py",                  # layout staging
    str(pathlib.Path(__file__).resolve().parent.parent
        / "check-rodin-patch-subsistema.py"),
    str(pathlib.Path(__file__).resolve().parent.parent.parent
        / "scripts" / "check-rodin-patch-subsistema.py"),
]
CHECKER = next((c for c in _CANDIDATOS if c and pathlib.Path(c).is_file()), None)


def montar(root, patches):
    """patches: lista de (nome, subject). Escreve series + arquivos."""
    d = pathlib.Path(root) / "patches" / "rodin"
    d.mkdir(parents=True)
    (d / "series").write_text("".join(n + "\n" for n, _ in patches))
    for nome, subject in patches:
        (d / nome).write_text(
            f"From: t <t@t>\nSubject: [PATCH] {subject}\n\n---\n"
            "diff --git a/x b/x\n")


BASE = [
    ("0001-arm64-dts-rodin-fuel-gauge.patch",
     "arm64: dts: rodin: add disabled BQ28Z610 fuel gauge"),
    ("0002-input-touchscreen-goodix.patch",
     "input: touchscreen: goodix-berlin: add gt9916r spi id"),
    ("0003-arm64-dts-rodin-consys-wifi.patch",
     "arm64: dts: rodin: consys/wifi reserved labels"),
]


def rodar(root, *extra):
    r = subprocess.run([sys.executable, CHECKER, "--root", str(root), *extra],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def setUpModule():
    # caca5 lane06: checker ausente/renomeado reprova, nunca skip
    # silencioso da classe inteira com CI verde.
    if not CHECKER:
        raise AssertionError("checker patch-subsistema nao encontrado")


class PatchSubsistema(unittest.TestCase):
    def test_gate_passa_so_com_primario(self):
        with tempfile.TemporaryDirectory() as td:
            montar(td, BASE)
            rc, out = rodar(td, "--gate", "charger,touch,gps-connsys")
            self.assertEqual(rc, 0, out)
            self.assertIn("PASS patch charger n=1", out)
            self.assertIn("PASS patch touch n=1", out)
            self.assertIn("PASS patch gps-connsys n=1", out)

    def test_default_21_falha_nomeando_sem_patch(self):
        with tempfile.TemporaryDirectory() as td:
            montar(td, BASE)
            rc, out = rodar(td)
            self.assertEqual(rc, 1, out)
            for sub in ("modem-ccci", "camera", "nfc", "fingerprint"):
                self.assertIn(f"FAIL patch {sub} n=0 sem-patch-primario", out)
            self.assertNotIn("PASS patch camera", out)

    def test_secundario_nao_promove_wifi_bt(self):
        # 0112 real: consys primario, wifi secundario -> wifi-bt NAO passa
        with tempfile.TemporaryDirectory() as td:
            montar(td, BASE)
            rc, out = rodar(td, "--gate", "wifi-bt")
            self.assertEqual(rc, 1, out)
            self.assertIn("FAIL patch wifi-bt n=0 sem-patch-primario "
                          "(qualquer-posicao=1)", out)

    def test_mutacao_patch_removido_falha(self):
        with tempfile.TemporaryDirectory() as td:
            montar(td, [p for p in BASE if "fuel-gauge" not in p[0]])
            rc, out = rodar(td, "--gate", "charger,touch")
            self.assertEqual(rc, 1, out)
            self.assertIn("FAIL patch charger n=0", out)
            self.assertIn("FAIL patch gate sem-patch-primario: charger", out)

    def test_mutacao_subsistema_trocado_falha(self):
        trocado = [("0001-arm64-dts-rodin-usb.patch",
                    "arm64: dts: rodin: add disabled ssusb")] + BASE[1:]
        with tempfile.TemporaryDirectory() as td:
            montar(td, trocado)
            rc, out = rodar(td, "--gate", "charger")
            self.assertEqual(rc, 1, out)
            self.assertIn("FAIL patch charger n=0", out)
            self.assertIn("PASS patch usb n=1", out)

    def test_primario_e_o_primeiro_tema(self):
        # 0003 real: drm/panthor -> display primario, gpu secundario
        patches = [("0001-drm-panthor-mali.patch",
                    "drm/panthor: add mediatek,mt6899-mali compatible")]
        with tempfile.TemporaryDirectory() as td:
            montar(td, patches)
            rc, out = rodar(td, "--gate", "gpu")
            self.assertEqual(rc, 1, out)
            self.assertIn("PASS patch display n=1", out)
            self.assertIn("FAIL patch gpu n=0", out)

    def test_integridade_sem_pass(self):
        casos = {
            "duplicado": BASE + [BASE[0]],
            "sem-subject": [("0001-x.patch", "")],
        }
        for nome, patches in casos.items():
            with self.subTest(nome), tempfile.TemporaryDirectory() as td:
                montar(td, patches)
                if nome == "sem-subject":
                    p = pathlib.Path(td) / "patches/rodin/0001-x.patch"
                    p.write_text("From: t <t@t>\n\nsem subject\n")
                rc, out = rodar(td, "--gate", "charger")
                self.assertEqual(rc, 1, out)
                self.assertIn("FAIL patch integridade", out)
                self.assertNotIn("PASS patch charger", out)
        with tempfile.TemporaryDirectory() as td:  # arquivo ausente
            montar(td, BASE)
            (pathlib.Path(td) / "patches/rodin" / BASE[0][0]).unlink()
            rc, out = rodar(td, "--gate", "charger")
            self.assertEqual(rc, 1, out)
            self.assertIn("FAIL patch integridade", out)

    def test_gate_desconhecido_falha(self):
        with tempfile.TemporaryDirectory() as td:
            montar(td, BASE)
            rc, out = rodar(td, "--gate", "charger,nao-existe")
            self.assertEqual(rc, 1, out)
            self.assertIn("subsistema-desconhecido", out)


if __name__ == "__main__":
    unittest.main()
