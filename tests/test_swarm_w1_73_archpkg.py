"""Testes w1-73-archpkg: PKGBUILD desenho 7.3, authorizes=false (HW0, NAO-FLASHABLE)."""
import importlib.util, itertools, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-archpkg"
spec_mod = importlib.util.spec_from_file_location("checker_w1_archpkg", LANE / "checker.py")
checker = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(checker)
SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))
PKGBUILD = (LANE / "PKGBUILD.desenho").read_text(encoding="utf-8")


class TestFixtures(unittest.TestCase):
    def test_fixtures(self):
        arquivos = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(arquivos), 13)  # >=12 + pass
        for arq in arquivos:
            with self.subTest(fixture=arq.name):
                erros = checker.validar(json.loads(arq.read_text(encoding="utf-8")))
                if arq.name.startswith("pass-"):
                    self.assertEqual(erros, [])
                else:
                    self.assertTrue(erros, f"{arq.name} deveria falhar")

    def test_spec_passa(self):
        self.assertEqual(checker.validar(SPEC), [])


class TestPkgbuildTexto(unittest.TestCase):
    def test_desenho_passa(self):
        self.assertEqual(checker.validar_pkgbuild(PKGBUILD), [])

    def test_mutacoes_texto_falham(self):
        mutacoes = {
            "sem-marcador": PKGBUILD.replace("NAO-FLASHABLE", "OK"),
            "pkgver-concreto": PKGBUILD.replace("pkgver=TBD_NAO_PUBLICAVEL", "pkgver=7.3.0"),
            "pkgrel-publicavel": PKGBUILD.replace("pkgrel=0", "pkgrel=1"),
            "arch-x86": PKGBUILD.replace("arch=('aarch64')", "arch=('x86_64')"),
            "arch-any": PKGBUILD.replace("arch=('aarch64')", "arch=('any')"),
            "skip": PKGBUILD.replace("sha256sums=('TBD')", "sha256sums=('SKIP')"),
            "sha-inventado": PKGBUILD.replace("sha256sums=('TBD')",
                                              "sha256sums=('" + "0" * 64 + "')"),
            "source-url": PKGBUILD.replace("source=('TBD-sem-url')",
                                           "source=('https://exemplo.invalid/k.tar.xz')"),
            "sem-trava-build": PKGBUILD.replace("return 1", "return 0", 1),
            "make-real": PKGBUILD.replace("return 1", "make Image\n  return 1", 1),
            "install-boot": PKGBUILD.replace("return 1",
                                             "install -Dm644 Image /boot/Image\n  return 1", 1),
            "sudo": PKGBUILD.replace("return 1", "sudo true\n  return 1", 1),
            "pacman": PKGBUILD.replace("return 1", "pacman -U x.pkg.tar.zst\n  return 1", 1),
            "mkinitcpio": PKGBUILD.replace("return 1", "mkinitcpio -P\n  return 1", 1),
            "dev-escrita": PKGBUILD.replace("return 1", "cp Image /dev/null\n  return 1", 1),
            "licenca": PKGBUILD.replace("GPL-2.0-only WITH Linux-syscall-note", "MIT"),
            "pkgbase-sem-desenho": PKGBUILD.replace("linux-rodin73-desenho", "linux-rodin"),
        }
        self.assertGreaterEqual(len(mutacoes), 12)
        for nome, texto in mutacoes.items():
            with self.subTest(mutacao=nome):
                self.assertTrue(checker.validar_pkgbuild(texto),
                                f"{nome} deveria falhar")


class TestMatriz(unittest.TestCase):
    def test_forma_6x7_so_bp(self):
        m = SPEC["matriz_etapa_gate"]
        self.assertEqual(sorted(m), sorted(checker.ETAPAS))
        celulas = [m[f][g]["estado"] for f in checker.ETAPAS for g in checker.GATES]
        self.assertEqual(len(celulas), 42)
        self.assertLessEqual(set(celulas), {"B", "P"})
        self.assertIn("B", celulas)

    def test_colunas_bloqueio_total(self):
        m = SPEC["matriz_etapa_gate"]
        for gate in ("kernel-73-bootavel", "ok-explicito-hw"):
            self.assertTrue(all(m[f][gate]["estado"] == "B" for f in checker.ETAPAS))

    def test_etapas_inertes(self):
        for f in SPEC["etapas"]:
            self.assertEqual(f["estado"], "somente-desenho")
            self.assertFalse(f["executada"] or f["publica_pacote"])


class TestAuthorizesSempreFalse(unittest.TestCase):
    def test_combinacoes_de_gates_2_7_por_etapa(self):
        for etapa in checker.ETAPAS:
            for r in range(len(checker.GATES) + 1):
                for combo in itertools.combinations(checker.GATES, r):
                    av = checker.avaliar_etapa(SPEC, etapa, combo)
                    self.assertIs(av["authorizes"], False)
                    self.assertIs(av["makepkg_authorized"], False)
                    self.assertIs(av["pacman_authorized"], False)
                    self.assertIs(av["flash_authorized"], False)
                    self.assertEqual(av["estado"], "somente-desenho")

    def test_etapa_desconhecida(self):
        self.assertIs(checker.avaliar_etapa(SPEC, "publicar-aur")["authorizes"], False)

    def test_varredura_recursiva(self):
        mut = json.loads(json.dumps(SPEC))
        mut["matriz_etapa_gate"]["build-desenho"]["ok-explicito-hw"]["hw_authorized"] = True
        self.assertTrue(checker.validar(mut))


class TestIdentidadeEOrdem(unittest.TestCase):
    def test_identidade_travada(self):
        i = SPEC["identidade_desenho"]
        self.assertEqual(i["pkgbase"], "linux-rodin73-desenho")
        self.assertEqual(i["arch"], ["aarch64"])
        self.assertIsNone(i["pkgver"]); self.assertIsNone(i["pkgrel"])
        self.assertIsNone(i["epoch"])
        f = SPEC["source_integridade"]
        self.assertEqual(f["sha256sums"], [None]); self.assertFalse(f["skip_checksum"])
        self.assertIsNone(f["assinatura"])

    def test_precedencias_e_desfazer(self):
        ordem = SPEC["ordem_etapas"]
        pos = {f: i for i, f in enumerate(ordem)}
        for a, b in checker.PRECEDENCIA:
            self.assertLess(pos[a], pos[b])
        self.assertEqual(SPEC["ordem_desfazer"], list(reversed(ordem)))
        self.assertEqual(ordem[-1], "install-hooks")


class TestDoc(unittest.TestCase):
    def test_doc_matriz_e_travas(self):
        doc = (ROOT / "docs/swarm/w1-73-archpkg.md").read_text(encoding="utf-8")
        for termo in checker.ETAPAS + checker.GATES:
            self.assertIn(termo, doc)
        for termo in ("NAO-FLASHABLE", "HW0", "authorizes=false", "sem push",
                      "42 celulas", "27 fixtures", "PKGBUILD.desenho",
                      "return 1", "SKIP"):
            self.assertIn(termo, doc)


if __name__ == "__main__":
    unittest.main()
