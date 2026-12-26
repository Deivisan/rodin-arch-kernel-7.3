"""Testes da lane w1-73-overlay (offline, NAO-FLASHABLE, HW0)."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LANE = RAIZ / "lab/swarm/w1-73-overlay"
spec = importlib.util.spec_from_file_location(
    "check_overlay", LANE / "check_overlay.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

MOTIVOS = {
    "fail_authorizes": "authorizes", "fail_flashable": "NAO-FLASHABLE",
    "fail_verdict_desbloqueado": "BLOCKED",
    "fail_gate_pass_inventado": "NAO-RODADO",
    "fail_hw_executado": "hw_executado",
    "fail_null_com_dado": "null honesto",
    "fail_extraido_parcial": "parcial",
    "fail_chave_extra_topo": "chaves",
    "fail_float_totalsize": "float proibido",
    "fail_magic_errado": "magic", "fail_versao_fdt": "version",
    "fail_regiao_estoura_totalsize": "estoura totalsize",
    "fail_offset_desalinhado": "desalinhada",
    "fail_fragment_fora_sequencia": "sequencia",
    "fail_target_duplo": "exatamente um",
    "fail_target_nenhum": "exatamente um",
    "fail_target_path_relativo": "caminho absoluto",
    "fail_phandle_duplicado": "phandle",
    "fail_fixup_offset_fora": "fora de fragment@",
    "fail_label_sem_fixup": "sem __fixups__",
    "fail_fixup_fragment_errado": "target_label",
    "fail_celula_fixup_e_local": "um dono",
    "fail_compatible_invalido": "compatible",
    "fail_dtbo_sem_extensao": ".dtbo",
    "fail_soma_fragments_maior_struct": "size_dt_struct",
    "fail_binding_como_fonte": "binding",
    "fail_sha_invalido": "sha256",
    "fail_base_mesmo_nome": "mesmo nome-base",
}


def ler(nome):
    return check.carregar((LANE / nome).read_text(encoding="utf-8"))


class OverlayTest(unittest.TestCase):
    def test_matriz_canonica_null_honesto(self):
        doc = ler("matriz.json")
        check.validar(doc)
        self.assertEqual(doc["overlay"]["estado"], "NAO_EXTRAIDO")
        self.assertIs(doc["authorizes"], False)
        self.assertIs(doc["flashable"], False)
        self.assertEqual(doc["hw_executado"], 0)

    def test_fixtures_pass_e_fail_com_motivo(self):
        fixtures = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for f in fixtures:
            doc = check.carregar(f.read_text(encoding="utf-8"))
            if f.name.startswith("pass_"):
                check.validar(doc)
            else:
                with self.assertRaises(check.Falha) as ctx:
                    check.validar(doc)
                self.assertIn(MOTIVOS[f.stem], str(ctx.exception), f.name)
        # nenhuma fixture orfa fora do mapa de motivos
        fails = {f.stem for f in fixtures if f.name.startswith("fail_")}
        self.assertEqual(fails, set(MOTIVOS))

    def test_cli_exit_codes(self):
        ok = subprocess.run([sys.executable, str(LANE / "check_overlay.py"),
                             str(LANE / "matriz.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        mau = subprocess.run([sys.executable, str(LANE / "check_overlay.py"),
                              str(LANE / "fixtures/fail_flashable.json")],
                             capture_output=True, text=True)
        self.assertEqual(mau.returncode, 1)
        sem = subprocess.run([sys.executable, str(LANE / "check_overlay.py")],
                             capture_output=True, text=True)
        self.assertEqual(sem.returncode, 2)

    def test_mutacoes_fail_closed(self):
        base = ler("fixtures/pass_dois_fragments_label_fixup_sintetico.json")
        mutacoes = [
            lambda d: d.update(authorizes=0),          # 0 nao e false
            lambda d: d.update(flashable=0),
            lambda d: d["gates"].update(hw="PASS"),
            lambda d: d["overlay"]["fragments"][0].update(phandle=0),
            lambda d: d["overlay"]["fragments"][0].update(phandle=True),
            lambda d: d["overlay"]["fragments"][0].update(nos=["a@0", "a@0"]),
            lambda d: d["overlay"].update(compatible=[]),
            lambda d: d["overlay"]["fdt"].update(off_dt_strings=40),
            lambda d: d["proveniencia"].update(fonte="hw73"),
            lambda d: d["proveniencia"].update(metodo="extracao_overlay"),
            lambda d: d.pop("overlay"),
        ]
        for i, mut in enumerate(mutacoes):
            doc = copy.deepcopy(base)
            mut(doc)
            with self.assertRaises(check.Falha, msg=f"mutacao {i}"):
                check.validar(doc)

    def test_json_estrito(self):
        for texto in ('{"a": 1, "a": 2}', '{"a": NaN}', '{"a": Infinity}',
                      "nao-json"):
            with self.assertRaises(check.Falha):
                check.carregar(texto)

    def test_fixtures_uma_linha(self):
        for f in (LANE / "fixtures").glob("*.json"):
            self.assertEqual(f.read_text(encoding="utf-8").count("\n"), 1,
                             f.name)
            json.loads(f.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
