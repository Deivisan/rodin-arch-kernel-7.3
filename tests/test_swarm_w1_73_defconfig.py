#!/usr/bin/env python3
"""Testes offline w1-73-defconfig: fragmento 7.3 fail-closed NAO-FLASHABLE."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-defconfig"
spec = importlib.util.spec_from_file_location(
    "check_defconfig", LANE / "check_defconfig.py")
ck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
FRAG = (LANE / "rodin-7.3.fragment").read_text()


class W173Defconfig(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        self.assertIs(r["nao_flashable"], True)
        for f in ("flashable", "executar", "authorizes",
                  "flash_reboot_ufs_autorizado"):
            self.assertIs(r[f], False, f)
        return r

    def test_pass_teto_offline(self):
        r = self.avaliar(load("pass-fragmento-proposto.json"))
        self.assertEqual(
            r["veredito"],
            "FRAGMENTO_PROPOSTO_PEDIR_REVISAO_EXECUCAO_PROIBIDA")
        self.assertEqual(r["bloqueadores"], [])

    def test_fixtures_fail_bloqueiam_minimo_12(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            r = self.avaliar(json.loads(f.read_text()))
            self.assertTrue(r["bloqueadores"], f.name)
            self.assertEqual(r["veredito"], "BLOQUEADO_DEFCONFIG_7_3", f.name)

    def test_matriz_integra_allowlist(self):
        m = json.loads((LANE / "matriz.json").read_text())
        self.assertIs(m["nao_flashable"], True)
        self.assertIs(m["flashable"], False)
        self.assertIs(m["executar"], False)
        self.assertIs(m["authorizes"], False)
        nomes = [s["simbolo"] for s in m["simbolos"]]
        self.assertEqual(nomes, sorted(set(nomes)))
        self.assertGreaterEqual(len(nomes), 15)
        for s in m["simbolos"]:
            # Nenhum simbolo se declara provado na arvore 7.3.
            self.assertEqual(s["fonte_status"], "verificar-7.3", s["simbolo"])
            for campo in ("categoria", "tipo", "valor_esperado", "risco",
                          "gate", "evidencia_necessaria"):
                self.assertTrue(str(s[campo]).strip(), (s["simbolo"], campo))
            if s["boot_critico"]:
                self.assertEqual(s["valor_esperado"], "y", s["simbolo"])
        proibidos = {p["simbolo"] for p in m["proibidos"]}
        self.assertTrue({"CONFIG_DEVMEM", "CONFIG_DEVKMEM",
                         "CONFIG_MODULE_FORCE_LOAD"} <= proibidos)
        self.assertFalse(proibidos & set(nomes))

    def test_fragmento_canonico_pass_e_sincronizado(self):
        r = ck.avaliar_fragmento(FRAG)
        self.assertEqual(r["bloqueadores"], [])
        plano = load("pass-fragmento-proposto.json")
        esperado = {"%s=%s" % (s["simbolo"], s["valor"])
                    for s in plano["simbolos"]}
        linhas = {ln for ln in FRAG.splitlines() if ln.startswith("CONFIG_")}
        self.assertEqual(linhas, esperado)
        self.assertIn("NAO-FLASHABLE", FRAG.splitlines()[0])
        self.assertIn('CONFIG_LOCALVERSION="-rodin-7.3-nao-flashable"', FRAG)

    def test_fragmento_defeitos_bloqueiam(self):
        casos = [
            FRAG.replace("NAO-FLASHABLE", "FLASHABLE"),          # sem selo
            FRAG.replace("CONFIG_MTK_TIMER=y\n", ""),            # ausente
            FRAG + "CONFIG_MTK_TIMER=y\n",                       # duplicado
            FRAG.replace("CONFIG_ARM64=y", "CONFIG_ARM64=m"),    # bool=m
            FRAG.replace("CONFIG_NR_CPUS=8", "CONFIG_NR_CPUS=4"),
            FRAG.replace("\n", "\r\n"),                          # CRLF
            FRAG.rstrip("\n"),                                   # sem \n final
            FRAG + "CONFIG_DEVMEM=y\n",                          # proibido
            FRAG + "CONFIG_ZZZ_INVENTADO=y\n",                   # fora allowlist
            FRAG.replace("CONFIG_THERMAL=y", "CONFIG_THERMAL = y"),
            FRAG.replace("CONFIG_THERMAL=y", "thermal=y"),
            "", None, 0,
        ]
        for texto in casos:
            r = ck.avaliar_fragmento(texto)
            self.assertTrue(r["bloqueadores"], repr(texto)[:80])
            self.assertIs(r["flashable"], False)

    def test_fragmento_not_set_proibido_eh_unico_caminho(self):
        # DEVMEM como not-set explicito nao e' o defeito; mas fora da
        # allowlist/ordem ele ainda bloqueia por outros motivos nomeados.
        r = ck.avaliar_fragmento(FRAG + "# CONFIG_DEVMEM is not set\n")
        self.assertNotIn("simbolo_proibido:CONFIG_DEVMEM",
                         r["bloqueadores"])
        self.assertTrue(r["bloqueadores"])

    def test_tipos_estritos_bool(self):
        for valor in (0, 1, "false", "true", None, []):
            p = load("pass-fragmento-proposto.json")
            p["executar"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))
        for valor in (1, "true", None):
            p = load("pass-fragmento-proposto.json")
            p["nao_flashable"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))

    def test_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], "CONFIG_ARM64=y", 0,
                  {"simbolos": "CONFIG_ARM64=y"},
                  {"executar": 0, "authorizes": 0, "nao_flashable": 1}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"],
                            repr(p))

    def test_boot_critico_nunca_modulo(self):
        m = json.loads((LANE / "matriz.json").read_text())
        for s in m["simbolos"]:
            if not s["boot_critico"]:
                continue
            p = load("pass-fragmento-proposto.json")
            alvo = next(x for x in p["simbolos"]
                        if x["simbolo"] == s["simbolo"])
            alvo["valor"] = "m"
            bloqueadores = self.avaliar(p)["bloqueadores"]
            self.assertTrue(any(x.startswith("boot_critico_como_modulo")
                                or x.startswith("valor_")
                                for x in bloqueadores), s["simbolo"])

    def test_audio_modulo_sem_playback(self):
        p = load("pass-fragmento-proposto.json")
        audio = next(x for x in p["simbolos"]
                     if x["simbolo"] == "CONFIG_SND_SOC_MEDIATEK")
        self.assertEqual(audio["valor"], "m")
        audio["valor"] = "y"  # promover audio exige revisar matriz/lane audio
        self.assertTrue(self.avaliar(p)["bloqueadores"])

    def test_contrabando_em_texto_livre_bloqueia(self):
        for token in ("fastboot boot x.img", "dd if=/dev/block/sda",
                      "insmod audio.ko", "aplay teste.wav"):
            p = load("pass-fragmento-proposto.json")
            p["simbolos"][0]["evidencia"] += " depois " + token
            self.assertTrue(any(x.startswith("token_execucao")
                                for x in self.avaliar(p)["bloqueadores"]),
                            token)

    def test_identidade_e_proibidos(self):
        for campo, valor in (("kernel", "6.6"), ("device", "moonstone"),
                             ("soc", "MT6897"), ("lane", "w1-66-defconfig")):
            p = load("pass-fragmento-proposto.json")
            p[campo] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], campo)
        p = load("pass-fragmento-proposto.json")
        p["proibidos"] = p["proibidos"] + ["flash"]
        self.assertIn("proibidos_duplicado",
                      self.avaliar(p)["bloqueadores"])

    def test_cli_exit_codes(self):
        def run(arg):
            return subprocess.run(
                [sys.executable, str(LANE / "check_defconfig.py"), str(arg)],
                capture_output=True, text=True)
        self.assertEqual(run(LANE / "fixtures/pass-fragmento-proposto.json")
                         .returncode, 0)
        self.assertEqual(run(LANE / "rodin-7.3.fragment").returncode, 0)
        self.assertEqual(run(LANE / "fixtures/fail-devmem-ligado.json")
                         .returncode, 1)
        self.assertEqual(run(LANE / "fixtures/nao-existe.json").returncode, 2)
        sem_args = subprocess.run(
            [sys.executable, str(LANE / "check_defconfig.py")],
            capture_output=True, text=True)
        self.assertEqual(sem_args.returncode, 2)


if __name__ == "__main__":
    unittest.main()
