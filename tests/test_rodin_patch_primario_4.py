#!/usr/bin/env python3
"""Registro primario wifi-bt/camera/nfc/fingerprint (lane 09).

GREEN: serie sintetica com os 4 patches primarios reais
(0130 camera, 0131 nfc, 0132 fingerprint, 0133 wifi-bt) passa em
--primarios-4. RED (mutantes): remover qualquer um dos 4 da
series, remover o esqueleto entregue, apagar a marca disabled ou
trocar o conteudo do patch TEM que dar rc=1 nomeando o subsistema.
HW=0, NAO-FLASHABLE: so texto em tmp, nenhum patch aplicado.
"""
import copy
import pathlib
import subprocess
import sys
import tempfile
import unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
CHECKER = RAIZ / "scripts" / "check-rodin-patch-subsistema.py"

# (nome real na serie, subject real, esqueleto disabled entregue)
QUATRO = [
    ("0133-net-wireless-mediatek-add-MT6899-wifi-bt-skeleton.patch",
     "net: wireless: mediatek: add MT6899 wifi-bt skeleton",
     "drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.c"),
    ("0130-arm64-dts-mt6899-rodin-add-disabled-camera-seninf-camisp.patch",
     "arm64: dts: mt6899-rodin: add disabled camera seninf/camisp",
     "arch/arm64/boot/dts/mediatek/mt6899-camera.dtsi"),
    ("0131-nfc-mt6899-rodin-fail-closed-skeleton-disabled.patch",
     "nfc: mt6899-rodin: add fail-closed NFC skeleton, disabled only",
     "drivers/nfc/nfc-mt6899-rodin.c"),
    ("0132-input-fingerprint-rodin-disabled-only-gate.patch",
     "input: fingerprint: rodin disabled-only gate, no enroll",
     "drivers/input/rodin-fingerprint.c"),
]
SUBS = ["wifi-bt", "camera", "nfc", "fingerprint"]


def montar(root, patches):
    d = pathlib.Path(root) / "patches" / "rodin"
    d.mkdir(parents=True)
    (d / "series").write_text("".join(n + "\n" for n, _, _ in patches))
    for nome, subject, esqueleto in patches:
        (d / nome).write_text(
            f"From: t <t@t>\nSubject: [PATCH] {subject}\n\n"
            "status disabled, fail-closed\n---\n"
            f"diff --git a/{esqueleto} b/{esqueleto}\n"
            f"+++ b/{esqueleto}\n")


def rodar(root):
    r = subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root),
         "--primarios-4", "--gate", ",".join(SUBS)],
        capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


class PatchPrimario4(unittest.TestCase):
    def test_green_quatro_registros(self):
        with tempfile.TemporaryDirectory() as td:
            montar(td, QUATRO)
            rc, out = rodar(td)
            self.assertEqual(rc, 0, out)
            for sub in SUBS:
                self.assertIn(f"PASS patch-primario {sub} ", out)

    def test_green_repo_real(self):
        # layout do repo: a serie real tem que passar; nunca skip
        self.assertTrue((RAIZ / "patches/rodin/series").is_file())
        rc, out = rodar(RAIZ)
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS patch wifi-bt n=2", out)
        for sub in ("camera", "nfc", "fingerprint"):
            self.assertIn(f"PASS patch {sub} n=1", out)

    def test_mutantes_remover_cada_um_da_series(self):
        for i, sub in enumerate(SUBS):
            with self.subTest(sub), tempfile.TemporaryDirectory() as td:
                montar(td, [p for j, p in enumerate(QUATRO) if j != i])
                rc, out = rodar(td)
                self.assertEqual(rc, 1, out)
                self.assertIn(f"FAIL patch-primario {sub} ", out)
                self.assertIn("sem-registro-primario", out)

    def test_mutantes_esqueleto_e_disabled(self):
        casos = []
        for i, sub in enumerate(SUBS):
            sem_esq = copy.deepcopy(QUATRO)
            sem_esq[i] = (sem_esq[i][0], sem_esq[i][1], "drivers/outro.c")
            casos.append((f"esqueleto-{sub}", sem_esq, sub))
            sem_dis = copy.deepcopy(QUATRO)
            # subject e corpo sem 'disabled': patch vira enabled
            sem_dis[i] = (sem_dis[i][0],
                          sem_dis[i][1].replace("disabled", "enabled"),
                          sem_dis[i][2])
            casos.append((f"disabled-{sub}", sem_dis, sub))
        for nome, patches, sub in casos:
            with self.subTest(nome), tempfile.TemporaryDirectory() as td:
                montar(td, patches)
                if nome.startswith("disabled-"):
                    # corpo tambem sem a marca (montar escreve disabled)
                    p = pathlib.Path(td) / "patches/rodin" / patches[
                        SUBS.index(sub)][0]
                    p.write_text(p.read_text().replace(
                        "disabled", "enabled"))
                rc, out = rodar(td)
                self.assertEqual(rc, 1, out)
                self.assertIn(f"FAIL patch-primario {sub} ", out)

    def test_mutante_conteudo_trocado_e_vazio(self):
        with tempfile.TemporaryDirectory() as td:
            montar(td, QUATRO)
            d = pathlib.Path(td) / "patches" / "rodin"
            # conteudo do 0131 (nfc) no lugar do 0130 (camera)
            (d / QUATRO[1][0]).write_text((d / QUATRO[2][0]).read_text())
            rc, out = rodar(td)
            self.assertEqual(rc, 1, out)
            self.assertIn("FAIL patch-primario camera ", out)
        with tempfile.TemporaryDirectory() as td:
            montar(td, QUATRO)
            (pathlib.Path(td) / "patches/rodin" / QUATRO[0][0]
             ).write_text("")
            rc, out = rodar(td)
            self.assertEqual(rc, 1, out)
            self.assertIn("FAIL patch integridade", out)


if __name__ == "__main__":
    unittest.main()
