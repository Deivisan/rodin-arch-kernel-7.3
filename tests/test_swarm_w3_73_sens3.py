"""Contrato w3-73-sens3: PASS limpo + mutacoes fail-closed (>=12)."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab" / "swarm" / "w3-73-sens3"))
import sens3_check as chk  # noqa: E402

BASE = json.loads((ROOT / "lab/swarm/w3-73-sens3/contract.json").read_text())


def mut(fn):
    c = copy.deepcopy(BASE)
    fn(c)
    return chk.validate(c)


class Sens3Test(unittest.TestCase):
    def assertFails(self, fn):
        self.assertTrue(mut(fn), "mutacao deveria falhar (fail-closed)")

    def test_01_contrato_limpo_passa(self):
        self.assertEqual(chk.validate(copy.deepcopy(BASE)), [])

    def test_02_mount_candidatos_sao_24_det_mais_um(self):
        self.assertEqual(chk.mount_candidate_count(), 24)

    def test_03_flashable_true_falha(self):
        self.assertFails(lambda c: c.update(flashable=True))

    def test_04_hw_evidence_true_falha(self):
        self.assertFails(lambda c: c.update(hw_evidence=True))

    def test_05_authorizes_nao_vazio_falha(self):
        self.assertFails(lambda c: c.update(authorizes=["flash"]))

    def test_06_actions_now_nao_vazio_falha(self):
        self.assertFails(lambda c: c.update(actions_now=["reboot"]))

    def test_07_mount_selecionado_falha(self):
        self.assertFails(lambda c: c["accel"].update(mount_selected="+Y"))

    def test_08_mount_candidatos_errado_falha(self):
        self.assertFails(lambda c: c["accel"].update(mount_candidates=23))

    def test_09_determinante_reflexao_falha(self):
        self.assertFails(lambda c: c["accel"].update(mount_determinant=-1))

    def test_10_orientacao_trocada_falha(self):
        self.assertFails(lambda c: c["accel"]["orientation_map"].update(normal="-Y"))

    def test_11_flat_definido_falha(self):
        self.assertFails(lambda c: c["accel"]["orientation_map"].update(flat="normal"))

    def test_12_tolerancia_angular_larga_falha(self):
        self.assertFails(lambda c: c["accel"].update(angle_tolerance_deg=40))

    def test_13_tolerancia_norma_larga_falha(self):
        self.assertFails(lambda c: c["accel"].update(norm_tolerance_m_s2=3.0))

    def test_14_calibracao_accel_chutada_falha(self):
        self.assertFails(lambda c: c["accel"].update(calibration_offset=[0, 0, 0]))

    def test_15_als_canal_extra_falha(self):
        self.assertFails(lambda c: c["als"].update(
            channels=["in_illuminance_input", "in_illuminance_raw"]))

    def test_16_als_threshold_chutado_falha(self):
        self.assertFails(lambda c: c["als"].update(thresholds={"dark": 10}))

    def test_17_mag_unidade_chutada_falha(self):
        self.assertFails(lambda c: c["mag"].update(unit="uT"))

    def test_18_mag_heading_escolhido_falha(self):
        self.assertFails(lambda c: c["mag"].update(heading_formula="atan2(y,x)"))

    def test_19_mag_candidato_removido_falha(self):
        self.assertFails(lambda c: c["mag"].update(heading_candidates=["atan2(y,x)"]))

    def test_20_proximity_distancia_chutada_falha(self):
        self.assertFails(lambda c: c["proximity"].update(distance="cm"))

    def test_21_proximity_histerese_invertida_falha(self):
        self.assertFails(lambda c: c["proximity"]["hysteresis"].update(
            near_below=800, far_above=500))

    def test_22_proximity_histerese_nao_sintetica_falha(self):
        self.assertFails(lambda c: c["proximity"]["hysteresis"].update(synthetic=False))

    def test_23_proxy_entrega_suspenso_falha(self):
        self.assertFails(lambda c: c["proxy"].update(deliver_while_suspended=True))

    def test_24_proxy_sem_claim_falha(self):
        self.assertFails(lambda c: c["proxy"].update(claim_required=False))

    def test_25_gate_desbloqueado_falha(self):
        self.assertFails(lambda c: c["gates"][0].update(status="done"))

    def test_26_gate_evidencia_inventada_falha(self):
        self.assertFails(lambda c: c["gates"][0].update(evidence="log.txt"))

    def test_27_gate_removido_falha(self):
        self.assertFails(lambda c: c.update(gates=c["gates"][:-1]))

    def test_28_chave_extra_topo_falha(self):
        self.assertFails(lambda c: c.update(okay=True))

    def test_29_bool_no_lugar_de_numero_falha(self):
        self.assertFails(lambda c: c["accel"].update(angle_tolerance_deg=True))

    def test_30_clock_source_chutado_falha(self):
        self.assertFails(lambda c: c["timestamps"].update(clock_source="boottime"))


if __name__ == "__main__":
    unittest.main()
