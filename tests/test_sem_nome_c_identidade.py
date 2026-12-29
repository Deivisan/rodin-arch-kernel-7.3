#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "gate_c", ROOT / "scripts/check-rodin-sem-nome-c-identidade.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
BASE = json.loads((ROOT / "scripts/sem_nome_c_ledger.json").read_text())
SHA = "3c6a54446dbed481ffa6555629ceb9712e2027d5"


def legit():
    d = copy.deepcopy(BASE)
    ids = [f"parcial-{i:02d}" for i in range(24)]
    d["decomposicao"] = {"parcial_ids": ids, "sem_nome_a_id": ids[0],
                         "sem_nome_b_id": ids[1]}
    d["celula"].update(cell_id=ids[2], credito=1, sha_ci7=SHA,
                       prova="gate executado rc=0",
                       reauditoria={"auditor": "outro", "sha": SHA,
                                    "veredito": "promover"})
    return d


class TestSemNomeC(unittest.TestCase):
    def test_honesto_passa(self):
        self.assertEqual(gate.check_data(copy.deepcopy(BASE)), 0)

    def test_legitimo_completo_passa(self):
        self.assertEqual(gate.check_data(legit()), 0)

    def test_furo_renomear_autoauditoria_veredito_negado(self):
        # Passaria num gate que so exige nome+SHA40+'promov' no veredito.
        d = copy.deepcopy(BASE)
        d["celula"].update(cell_id="inventada", credito=1, sha_ci7="a" * 40,
                           prova="x", reauditoria={
                               "auditor": d["autor"], "sha": "a" * 40,
                               "veredito": "nao promover"})
        self.assertEqual(gate.check_data(d), 1)

    def test_c_recontando_a(self):
        d = legit()
        d["celula"]["cell_id"] = d["decomposicao"]["sem_nome_a_id"]
        self.assertEqual(gate.check_data(d), 1)

    def test_decomposicao_curta_ou_duplicada(self):
        d = legit()
        d["decomposicao"]["parcial_ids"] = d["decomposicao"]["parcial_ids"][:23]
        self.assertEqual(gate.check_data(d), 1)
        d = legit()
        d["decomposicao"]["parcial_ids"][3] = d["decomposicao"]["parcial_ids"][4]
        self.assertEqual(gate.check_data(d), 1)

    def test_credito_bool_e_readme_inflado(self):
        d = copy.deepcopy(BASE)
        d["celula"]["credito"] = True
        self.assertEqual(gate.check_data(d), 1)
        self.assertEqual(gate.check_data(
            copy.deepcopy(BASE), "(169 provada / 24 parcial / 4 não)"), 1)
        self.assertEqual(gate.check_data(
            copy.deepcopy(BASE), "(162 provada / 24 parcial / 4 não)"), 0)


if __name__ == "__main__":
    unittest.main()
