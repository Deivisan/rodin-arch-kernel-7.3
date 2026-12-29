#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Prova offline das 4 celulas `nao` (suspend>iommu-smi>gpu>ufs).

NAO-FLASHABLE, HW=0. Nao credita % nem promove celula: so amarra,
num gate unico, a prova exigida pela reauditoria lane3 para um
futuro `nao`->`parcial` (CI 7/7 mesmo SHA + reauditoria externa):
pin not-set exato (defconfig+seed-off), binding no conjunto
dt_binding_check (scripts/ci/dt-binding-expected.txt), objeto
compile-only em OBJECTS do mini-build com assert nm exato do
probe, e denylist de simbolos de atuacao no objeto.

Sem --nm-dir: so fiacao estatica, nao afirma objeto nenhum.
Com --nm-dir <dir>: le <dir>/<celula>.nm (saida llvm-nm do .o
real do ci-build) e exige probe exato presente + zero simbolo
indefinido (U) da denylist. Flip de pin/okay/Panfrost/SUSPEND,
binding fora do conjunto ou objeto fora de OBJECTS = FAIL.
"""
import argparse
import re
import sys
from pathlib import Path

# ordem = prioridade da auditoria (risco crescente, ufs por ultimo)
CELULAS = [
    {
        "nome": "suspend",
        "pins_off": ["MTK_MT6899_SUSPEND_RODIN", "SUSPEND", "PM_SLEEP",
                     "CPU_IDLE", "ARM_PSCI_CPUIDLE"],
        "pins_on": [],
        "bindings": ["power/mediatek,mt6899-suspend.yaml"],
        "obj": "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.o",
        "probe": "mt6899_suspend_probe",
        "deny": r"(pm_suspend|suspend_set_ops|cpu_idle_\w+|psci_\w+|"
                r"arm_cpuidle_\w+|register_syscore_ops|dev_pm_\w+)",
        "dts": [("arch/arm64/boot/dts/mediatek/mt6899.dtsi",
                 "mediatek,mt6899-suspend")],
    },
    {
        "nome": "iommu-smi",
        "pins_off": ["MTK_MT6899_IOMMU_SMI"],
        "pins_on": [],
        "bindings": ["iommu/mediatek,mt6899-iommu.yaml",
                     "iommu/mediatek,mt6899-smi-common.yaml",
                     "iommu/mediatek,mt6899-smi-larb.yaml"],
        "obj": "drivers/iommu/mtk-iommu-smi-mt6899.o",
        "probe": "mtk_iommu_smi_mt6899_probe",
        "deny": r"(iommu_domain_\w+|iommu_map\w*|iommu_unmap\w*|"
                r"iova_\w+|dma_map_\w+|of_iommu_\w+|"
                r"iommu_device_register\w*)",
        "dts": [("arch/arm64/boot/dts/mediatek/mt6899-iommu-smi.dtsi",
                 "mediatek,mt6899-smi-common"),
                ("arch/arm64/boot/dts/mediatek/mt6899-iommu-smi.dtsi",
                 "mediatek,mt6899-smi-larb")],
    },
    {
        "nome": "gpu",
        "pins_off": ["RODIN_MT6899_GPU", "DRM_PANFROST"],
        "pins_on": ["CONFIG_DRM_PANTHOR=m"],
        "bindings": ["gpu/mediatek,mt6899-mali.yaml"],
        "obj": "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.o",
        "probe": "rodin_mt6899_gpu_probe",
        "deny": r"(drm_dev_register|drm_dev_alloc|devm_drm_\w+|"
                r"panfrost_\w+|panthor_\w+)",
        "dts": [("arch/arm64/boot/dts/mediatek/mt6899-gpu.dtsi",
                 "mediatek,mt6899-mali")],
    },
    {
        "nome": "ufs",
        "pins_off": ["SCSI_UFS_MT6899_GATE"],
        "pins_on": [],
        "bindings": ["ufs/mediatek,mt6899-ufs.yaml"],
        "obj": "drivers/ufs/host/ufs-mt6899.o",
        "probe": "ufs_mt6899_probe",
        "deny": r"(ufshcd_\w+|scsi_\w+|blk_mq_\w+|blk_\w+|"
                r"regulator_enable|regulator_disable|clk_enable|"
                r"clk_prepare_enable|pm_runtime_\w+|phy_power_on|"
                r"reset_control_deassert)",
        "dts": [("arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi",
                 "mediatek,mt6899-ufshci"),
                ("arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi",
                 "mediatek,mt6899-ufsphy")],
    },
]


def ler(root, rel, fails):
    p = root / rel
    if not p.is_file() or p.stat().st_size == 0:
        fails.append(f"ausente/vazio: {rel}")
        return ""
    return p.read_text(errors="replace")


def check(root, nm_dir=None):
    fails = []
    defconfig = ler(root, "arch/arm64/configs/rodin_defconfig", fails)
    seed = ler(root, "arch/arm64/configs/seed-off.config", fails)
    expected = ler(root, "scripts/ci/dt-binding-expected.txt", fails)
    mini = ler(root, "scripts/ci/mini-build.sh", fails)
    exp_set = {ln.strip() for ln in expected.splitlines() if ln.strip()}
    if "check-rodin-quatro-celulas-offline.py" not in mini \
            or "--nm-dir" not in mini:
        fails.append("mini-build sem chamada deste gate com --nm-dir")

    # gpu: esqueleto nunca combinado com Panfrost (JM != CSF)
    kcfg_gpu = ler(root, "drivers/gpu/rodin-mt6899-gpu/Kconfig", fails)
    if not re.search(r"^\s*depends on .* !DRM_PANFROST\b", kcfg_gpu,
                     re.M):
        fails.append("gpu: Kconfig sem depends !DRM_PANFROST")

    for c in CELULAS:
        nome = c["nome"]
        for sym in c["pins_off"]:
            pin = f"# CONFIG_{sym} is not set"
            for rotulo, texto in (("defconfig", defconfig),
                                  ("seed-off", seed)):
                if pin not in texto.splitlines():
                    fails.append(f"{nome}: pin exato ausente em "
                                 f"{rotulo}: {pin} (flip?)")
                if re.search(rf"^CONFIG_{sym}=[ym]$", texto, re.M):
                    fails.append(f"{nome}: CONFIG_{sym} ligado em "
                                 f"{rotulo} (flip proibido)")
        for pin in c["pins_on"]:
            if pin not in defconfig.splitlines():
                fails.append(f"{nome}: pin exato ausente: {pin}")
        for b in c["bindings"]:
            if b not in exp_set:
                fails.append(f"{nome}: binding fora do conjunto "
                             f"dt_binding_check: {b}")
            ler(root, f"Documentation/devicetree/bindings/{b}", fails)
        if c["obj"] not in mini:
            fails.append(f"{nome}: objeto fora de OBJECTS do "
                         f"mini-build: {c['obj']}")
        # nm real do objeto gerado no mini-build p/ este gate
        if f"{nome}.nm" not in mini:
            fails.append(f"{nome}: geracao de {nome}.nm ausente no "
                         f"mini-build")
        # no DTS presente; okay so o uart0 em mt6899.dtsi (=1),
        # zero nos demais arquivos (flip do no = contagem muda)
        for rel, compat in c["dts"]:
            texto = ler(root, rel, fails)
            if compat not in texto:
                fails.append(f"{nome}: compatible ausente em {rel}: "
                             f"{compat}")
            esperado = 1 if rel.endswith("/mt6899.dtsi") else 0
            if texto.count('status = "okay"') != esperado:
                fails.append(f"{nome}: okay!={esperado} em {rel} "
                             f"(flip proibido)")
        if nm_dir is not None:
            nm = ler(Path(nm_dir), f"{nome}.nm", fails)
            if nm and not re.search(
                    r"^[0-9a-f]+ [tT] " + re.escape(c["probe"]) + r"$",
                    nm, re.M):
                fails.append(f"{nome}: probe exato ausente do nm "
                             f"real: {c['probe']}")
            for ln in nm.splitlines():
                m = re.match(r"^\s*U " + c["deny"] + r"$", ln)
                if m:
                    fails.append(f"{nome}: simbolo de atuacao no "
                                 f"objeto: {ln.strip()}")
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--nm-dir", default=None,
                    help="dir com <celula>.nm do ci-build (opcional)")
    a = ap.parse_args()
    fails = check(Path(a.root), a.nm_dir)
    if fails:
        for f in fails:
            print(f"FAIL quatro-celulas: {f}", file=sys.stderr)
        return 1
    modo = "nm real" if a.nm_dir else "fiacao estatica (sem objeto)"
    print(f"quatro-celulas OK: suspend>iommu-smi>gpu>ufs pins/"
          f"bindings/objetos/denylist ({modo}); HW=0, sem credito")
    return 0


if __name__ == "__main__":
    sys.exit(main())
