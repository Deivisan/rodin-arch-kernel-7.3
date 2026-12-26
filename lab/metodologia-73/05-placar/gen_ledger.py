#!/usr/bin/env python3
"""Gera ledger.json: taxonomia 190 celulas + atribuicao legada com prova.

NAO-FLASHABLE, HW=0. Placar pinado 54/190=28,42% NAO sobe: esta lane so
decompoe parte das 54 legadas onde ha prova executavel rc=0 verificada
nesta lane no repo consolidado; o resto fica unattributed.
Presenca de arquivo (DTS disabled, driver esqueleto, patch, doc papel)
NAO e prova de celula -- so checker/teste rodado com rc=0 conta.
"""
import hashlib
import json
import pathlib
import sys

SUBSYSTEMS = [
    "boot-dt", "clocks", "pinctrl", "iommu-smi", "display", "gpu",
    "touch", "audio", "modem-ccci", "wifi-bt", "camera", "sensores",
    "termica-lvts", "charger", "usb", "ufs", "suspend", "opp-cpufreq",
    "nfc", "fingerprint", "gps-connsys",
]
DIMS = ["dt", "driver", "defconfig", "checker", "test", "doc",
        "patch", "binding", "build"]
EXTRA = [("boot-dt", "image")]  # 21*9 + 1 = 190

# cell_id -> (kind, ref relativa ao repo, comando rodado nesta lane, rc)
# Todos rc=0 medidos em 2026-12-26 nesta lane. Um arquivo = uma celula.
ATTRIBUTED = {
    "boot-dt/build": ("build-stub", "tests/test_qemu_smoke_rodin.py",
                      "python3 -B -m unittest tests.test_qemu_smoke_rodin"),
    "pinctrl/checker": ("checker", "scripts/check-pinctrl-mt6899.sh",
                        "bash scripts/check-pinctrl-mt6899.sh"),
    "pinctrl/test": ("test", "tests/test_pinctrl_mt6899.py",
                     "python3 -B -m unittest tests.test_pinctrl_mt6899"),
    "display/checker": ("checker", "scripts/check-rodin-display-panel-disabled.py",
                        "python3 -B scripts/check-rodin-display-panel-disabled.py"),
    "display/test": ("test", "tests/test_check_rodin_display_panel_disabled.py",
                     "python3 -B -m unittest tests.test_check_rodin_display_panel_disabled"),
    "gpu/checker": ("checker", "scripts/check-rodin-gpu-mali-disabled.py",
                    "python3 -B scripts/check-rodin-gpu-mali-disabled.py"),
    "touch/checker": ("checker", "scripts/check_display_touch_disabled.py",
                      "python3 -B scripts/check_display_touch_disabled.py arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"),
    "touch/test": ("test", "tests/test_goodix_gt9916r_storm_guard.py",
                   "python3 -B -m unittest tests.test_goodix_gt9916r_storm_guard"),
    "audio/checker": ("checker", "scripts/check-rodin-audio-afe-disabled.py",
                      "python3 -B scripts/check-rodin-audio-afe-disabled.py"),
    "wifi-bt/checker": ("checker", "scripts/check-rodin-connsys-disabled.py",
                        "python3 -B scripts/check-rodin-connsys-disabled.py"),
    "wifi-bt/test": ("test", "tests/test_connsys_mt6899.py",
                     "python3 -B -m unittest tests.test_connsys_mt6899"),
    "camera/checker": ("checker", "scripts/check-rodin-camera-disabled.py",
                       "python3 -B scripts/check-rodin-camera-disabled.py"),
    "sensores/test": ("test", "tests/test_scp_mt6899.py",
                      "python3 -B -m unittest tests.test_scp_mt6899"),
    "termica-lvts/checker": ("checker", "scripts/check-lvts-mt6899.py",
                             "python3 -B scripts/check-lvts-mt6899.py --staging ."),
    "charger/checker": ("checker", "scripts/check-rodin-mt6363-disabled.py",
                        "python3 -B scripts/check-rodin-mt6363-disabled.py"),
    "charger/test": ("test", "tests/test_check_rodin_mt6363_disabled.py",
                     "python3 -B -m unittest tests.test_check_rodin_mt6363_disabled"),
    "usb/checker": ("checker", "scripts/check-rodin-usb-disabled.py",
                    "python3 -B scripts/check-rodin-usb-disabled.py"),
    "ufs/checker": ("checker", "scripts/check-rodin-storage-guard.py",
                    "python3 -B scripts/check-rodin-storage-guard.py --dts arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi --defconfig arch/arm64/configs/rodin_defconfig"),
    "opp-cpufreq/test": ("test", "tests/test_cpufreq_hw_mt6899.py",
                         "python3 -B -m unittest tests.test_cpufreq_hw_mt6899"),
    "nfc/checker": ("checker", "scripts/check-rodin-nfc-ese.py",
                    "python3 -B scripts/check-rodin-nfc-ese.py"),
    "fingerprint/checker": ("checker", "scripts/check_fingerprint_disabled.py",
                            "python3 -B scripts/check_fingerprint_disabled.py"),
    # Lane09 reauditoria 2026-12-26 (HEAD 2cab468): rc=0 rodados nesta lane.
    "boot-dt/checker": ("checker", "scripts/check-mt6899-dtsi-includes.py",
                        "python3 -B scripts/check-mt6899-dtsi-includes.py"),
    "boot-dt/test": ("test", "tests/test_mt6899_dtsi_includes.py",
                     "python3 -B -m unittest tests.test_mt6899_dtsi_includes"),
    "clocks/checker": ("checker", "scripts/check-rodin-clk-parents.py",
                       "python3 -B scripts/check-rodin-clk-parents.py"),
    "iommu-smi/checker": ("checker", "scripts/check-rodin-emi-busprot.py",
                          "python3 -B scripts/check-rodin-emi-busprot.py"),
    "iommu-smi/test": ("test", "tests/test_check_rodin_emi_busprot.py",
                       "python3 -B -m unittest tests.test_check_rodin_emi_busprot"),
    "gpu/test": ("test", "tests/test_check_rodin_gpu_mali_disabled.py",
                 "python3 -B -m unittest tests.test_check_rodin_gpu_mali_disabled"),
    "audio/test": ("test", "tests/test_rodin_audio_afe_disabled.py",
                   "python3 -B -m unittest tests.test_rodin_audio_afe_disabled"),
    "modem-ccci/test": ("test", "tests/test_check_modem_ccci_disabled.py",
                        "python3 -B tests/test_check_modem_ccci_disabled.py"),
    "camera/test": ("test", "tests/test_rodin_camera_disabled.py",
                    "python3 -B -m unittest tests.test_rodin_camera_disabled"),
    "sensores/checker": ("checker", "scripts/check-scp-mt6899.sh",
                         "bash scripts/check-scp-mt6899.sh"),
    "termica-lvts/test": ("test", "tests/test_lvts_flip_gate.py",
                          "python3 -B -m unittest tests.test_lvts_flip_gate"),
    "usb/test": ("test", "tests/test_check_rodin_usb_disabled.py",
                 "python3 -B -m unittest tests.test_check_rodin_usb_disabled"),
    "ufs/test": ("test", "tests/test_rodin_storage_guard.py",
                 "python3 -B -m unittest tests.test_rodin_storage_guard"),
    "nfc/test": ("test", "tests/test_rodin_nfc_ese.py",
                 "python3 -B -m unittest tests.test_rodin_nfc_ese"),
    "fingerprint/test": ("test", "tests/test_check_fingerprint_disabled.py",
                         "python3 -B -m unittest tests.test_check_fingerprint_disabled"),
}

# Tentativas sem rc=0 nesta lane: NAO atribuidas (registro honesto).
REJECTED = [
    "clocks/test: REVOGADO lane09: test_clk_mt6899 rc=1 no HEAD (mux 3 != 4, 2 falhas); credito so volta com rc=0",
    "boot-dt/image: build Image+DTB documentado e da arvore stage16, nao desta main",
    "opp-cpufreq/checker: check-rodin-opp-cpufreq-disabled.sh exige DTB+fdtget (rc=1 sem arg)",
    "modem-ccci/checker, suspend/*, gps-connsys/*: sem checker/teste especifico rc=0 (connsys ja prova wifi-bt; reusar seria double-count)",
    "clocks/test alternativo test_check_rodin_clk_parents rc=0 recusado: embrulha o mesmo checker de clocks/checker (double-count semantico)",
]


def main(repo):
    repo = pathlib.Path(repo)
    cells = []
    for sub in SUBSYSTEMS:
        for dim in DIMS:
            cells.append((sub, dim))
    cells += EXTRA
    assert len(cells) == 190 and len(set(cells)) == 190
    out_cells = []
    for sub, dim in cells:
        cid = f"{sub}/{dim}"
        if cid in ATTRIBUTED:
            kind, ref, cmd = ATTRIBUTED[cid]
            data = (repo / ref).read_bytes()  # fail se sumiu
            out_cells.append({
                "cell_id": cid, "subsystem": sub, "dim": dim,
                "status": "attributed-legacy",
                "evidence": {
                    "kind": kind, "ref": ref, "rc": 0, "command": cmd,
                    "sha256": hashlib.sha256(data).hexdigest(),
                },
            })
        else:
            out_cells.append({
                "cell_id": cid, "subsystem": sub, "dim": dim,
                "status": "not-credited", "evidence": None,
            })
    decomposed = len(ATTRIBUTED)
    ledger = {
        "lane": "09-placar-ledger-reaudit",
        "kernel_target": "7.3", "device": "rodin", "soc": "MT6899",
        "claimed_verdict": "NAO-FLASHABLE",
        "flashable": False, "authorizes_flash": False,
        "executes_hardware": False,
        "forbidden_actions": ["flash", "reboot", "ufs-write",
                              "gpt-write", "dl0-playback"],
        "score": {"offline_numerator": 54, "denominator": 190,
                  "pct_x100": 2842, "hw_numerator": 0},
        "legacy_pool": 54,
        "decomposed": decomposed,
        "unattributed": 54 - decomposed,
        "subsystems": SUBSYSTEMS,
        "dims": DIMS,
        "extra_cells": [f"{s}/{d}" for s, d in EXTRA],
        "subsystems_not_reaudited": SUBSYSTEMS,
        "gates": {"G0": "pass-offline", "G1": "pending", "G2": "pending",
                  "G3": "pending", "G4": "pending", "G5": "blocked"},
        "taxonomy_note": (
            "Taxonomia nova proposta nesta lane (21 subsistemas x 9 "
            "dimensoes de evidencia + boot-dt/image = 190). A lista "
            "original das 54 legadas nao existe no repo (so o pin "
            "54/190 de w1-73-placar); atribuicao != recuperacao da "
            "lista original e nao sobe o placar."),
        "proof_rule": (
            "Celula atribuida exige checker/teste especifico do "
            "subsistema rodado nesta lane com rc=0, ref relativa e "
            "sha256 do arquivo; um arquivo prova no maximo uma celula. "
            "Presenca de DTS/driver/patch/doc nao conta."),
        "rejected_attempts": REJECTED,
        "cells": out_cells,
    }
    dest = pathlib.Path(__file__).with_name("ledger.json")
    dest.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n")
    print(f"cells=190 decomposed={decomposed} "
          f"unattributed={54 - decomposed} -> {dest}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1
         else "../../..")
