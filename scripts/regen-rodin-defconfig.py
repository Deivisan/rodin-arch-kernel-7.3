#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Regen fonte-unica do defconfig rodin (MT6899, HW=0, NAO-FLASHABLE).

Fonte unica: arch/arm64/configs/rodin_defconfig (simbolos, valores e
ordem). Tudo o resto e derivado e nao se edita a mao:

  * seed-off.config e GERADO daqui (espelho exato, mesma ordem);
    editar seed-off sem regerar = drift = FAIL.
  * fragmentos rodin-73-*.config so podem afirmar simbolo que ja
    exista, com o mesmo valor, no defconfig. Simbolo so-no-fragmento
    e drift (antes era so contado: 9 unicos em 6b5e294, incluindo
    CONFIG_I2C/PM/PM_GENERIC_DOMAINS=y sem pin no defconfig, ou seja
    merge de fragmentos ligava o que o defconfig nao declarava).

Uso:
  regen-rodin-defconfig.py [--root .]           # --check (default)
  regen-rodin-defconfig.py [--root .] --write   # regrava seed-off
  regen-rodin-defconfig.py [--root .] --self-test

--check regenera em memoria e compara byte a byte: diff nao-vazio,
fragmento divergente/so-no-fragmento, duplicado/conflito/malformado
ou CONFIG_X=n literal = FAIL (exit 1). --write e idempotente: a 2a
execucao nao muda nenhum byte. Exit 2 = uso/IO.

Pins fail-closed (noite-0400): espelho consistente nao basta --
apagar o pin da GPU dos tres espelhos e regerar o seed passava
limpo (drift por delecao). REQUIRED_PINS exige no defconfig (seed
segue byte-exato) PANTHOR=m (Mali-G720 Valhall CSF; =m, nunca =y
com o no DTS disabled), PANFROST/MALI_DISPLAY/IOMMU_SUPPORT/
MTK_IOMMU desligados (Panfrost e JM, geracao errada; Mali tem MMU
propria, no vendor sem iommus). REQUIRED_PINS tambem exige =n os
10 PINNED_OFF de check-rodin-defconfig-regen.py (fingerprint,
connsys, audio MT6363/MT6368/AW882XX, DSC, sensores, USB, gate
UFS e GPU): antes so o mini-build os exigia, e delecao consistente
deles passava neste regen/ci-guardas. A allowlist fragmento-only tambem
e exata por arquivo: afirmacao fora do fragmento canonico, ou
sumida dele, e FAIL -- nao e passe livre p/ qualquer fragmento.

Parser unico rodin_defconfig_parse.py (compartilhado com
check-defconfig-fonte-unica/check-rodin-defconfig-regen):
quase-not-set, valor fora da gramatica Kconfig e arquivo-fonte
fora do canon em arch/arm64/configs/ sao FAIL -- antes passavam
ou eram invisiveis nos tres gates.

LIMITE: isto nao e o regen Kconfig real (olddefconfig ->
savedefconfig), que exige Makefile/Kconfig/scripts/kconfig da arvore
pinada 7.3.11, ausentes neste repo overlay. Nao prova default nem
dependencia de simbolo; prova que nao ha segunda fonte divergindo.
"""
import argparse
import difflib
import pathlib
import shutil
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from rodin_defconfig_parse import parse, unknown_sources  # noqa: E402

CFG = "arch/arm64/configs"
DEFCONFIG = "rodin_defconfig"
SEED = "seed-off.config"
HEADER = (
    "# GERADO por scripts/regen-rodin-defconfig.py --write a partir de\n"
    "# arch/arm64/configs/rodin_defconfig (fonte unica). NAO editar a\n"
    "# mao: drift aqui reprova no --check/CI. Rodin MT6899,\n"
    "# NAO-FLASHABLE HW=0. Simbolos/valores/ordem identicos ao defconfig.\n"
)
# Fragmento-only fail-closed: bogus upstream (FOCALTECH_TOUCH, ausencia
# no defconfig e o off) e esqueleto local CCCI (canon so no fragmento
# skeleton; defconfig/seed com ele derrubam modem/display checkers).
# Exato por arquivo: simbolo -> (valor, fragmentos canonicos).
ALLOW_FRAGMENT_ONLY = {
    "CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH": (
        "n", frozenset({"rodin-73-display-touch.config",
                        "rodin-73-touch-dual.config"})),
    "CONFIG_MTK_CCCI_MT6899": (
        "n", frozenset({"rodin-73-modem-ccci-skeleton.config"})),
    "CONFIG_WLAN": (
        "n", frozenset({"rodin-73-connsys.config"})),
}
# GPU Mali-G720 (no DTS disabled, HW=0): pin obrigatorio no defconfig.
# Os 10 PINNED_OFF (=n) espelham check-rodin-defconfig-regen.py:
# mesma lista, para delecao consistente nao passar so aqui.
REQUIRED_PINS = {
    "CONFIG_DRM_PANTHOR": "m",
    "CONFIG_DRM_PANFROST": "n",
    "CONFIG_DRM_MALI_DISPLAY": "n",
    "CONFIG_IOMMU_SUPPORT": "n",
    "CONFIG_MTK_IOMMU": "n",
    "CONFIG_DRM_LIMA": "n",
    "CONFIG_RODIN_MT6899_GPU": "n",
    "CONFIG_INPUT_RODIN_FINGERPRINT": "n",
    "CONFIG_RODIN_CONNSYS_NMEA": "n",
    "CONFIG_SND_SOC_AW882XX_AMP_RODIN": "n",
    "CONFIG_SND_SOC_MT6899_MT6363_RODIN": "n",
    "CONFIG_SND_SOC_MT6368_CODEC_RODIN": "n",
    "CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899": "n",
    "CONFIG_RODIN_MT6899_SENSORS": "n",
    "CONFIG_RODIN_MT6899_USB": "n",
    "CONFIG_SCSI_UFS_MT6899_GATE": "n",
}


def render_seed(entries):
    return HEADER + "".join(
        f"# {s} is not set\n" if v == "n" else f"{s}={v}\n"
        for s, v in entries)


def audit(root):
    """Retorna (findings, stats, seed_gerado)."""
    cfg = pathlib.Path(root) / CFG
    findings = unknown_sources(p.name for p in cfg.glob("*"))
    defconfigs = sorted(p.name for p in cfg.glob("*_defconfig"))
    if defconfigs != [DEFCONFIG]:
        return [f"dupla-fonte: *_defconfig={defconfigs}"], {}, ""
    entries = parse((cfg / DEFCONFIG).read_text(), DEFCONFIG, findings)
    defc = dict(entries)
    generated = render_seed(entries)

    for sym, want in REQUIRED_PINS.items():
        if defc.get(sym) != want:
            findings.append(
                f"pin fail-closed ausente/divergente: {sym}="
                f"{defc.get(sym)!r} no {DEFCONFIG}, esperado ={want} "
                f"(pin fail-closed; delecao consistente nao passa)")

    on_disk = (cfg / SEED).read_text()
    if on_disk != generated:
        diff = list(difflib.unified_diff(
            on_disk.splitlines(), generated.splitlines(),
            f"{SEED} (disco)", f"{SEED} (gerado)", lineterm=""))
        findings.append(
            f"drift {SEED}: disco != gerado do {DEFCONFIG} "
            f"({len(diff)} linhas de diff; rode --write). "
            f"Primeiras: {diff[2:8]}")

    frags = sorted(cfg.glob("rodin-73-*.config"))
    frag_syms, only_frag = set(), set()
    allow_seen = set()
    for frag in frags:
        for sym, val in parse(frag.read_text(), frag.name, findings):
            frag_syms.add(sym)
            allow = ALLOW_FRAGMENT_ONLY.get(sym)
            if sym not in defc and allow and allow[0] == val \
                    and frag.name in allow[1]:
                only_frag.add(sym)
                allow_seen.add((sym, frag.name))
            elif sym not in defc and allow:
                only_frag.add(sym)
                findings.append(
                    f"drift {frag.name}: {sym}={val} fragmento-only "
                    f"fora do canon {sorted(allow[1])} ={allow[0]} "
                    f"(allowlist exata, nao passe livre)")
            elif sym not in defc:
                only_frag.add(sym)
                findings.append(
                    f"drift {frag.name}: {sym}={val} so-no-fragmento, "
                    f"ausente do {DEFCONFIG} (dobre no defconfig e "
                    f"regere, ou remova do fragmento)")
            elif defc[sym] != val:
                findings.append(
                    f"drift {frag.name}: {sym}={val} vs "
                    f"{DEFCONFIG} ={defc[sym]}")
    for sym, (val, canon) in ALLOW_FRAGMENT_ONLY.items():
        for name in sorted(canon):
            if (sym, name) not in allow_seen:
                findings.append(
                    f"drift {name}: afirmacao canonica {sym}={val} "
                    f"sumiu do fragmento (espelho fragmento-only)")
    stats = {"defconfig_syms": len(defc), "fragments": len(frags),
             "fragment_syms": len(frag_syms),
             "seed_lines": generated.count("\n"),
             "only_fragment": len(only_frag)}
    return findings, stats, generated


def self_test(root):
    base = pathlib.Path(root)
    cases = []

    def mutant(name, mutate):
        with tempfile.TemporaryDirectory() as td:
            dst = pathlib.Path(td)
            shutil.copytree(base / CFG, dst / CFG)
            mutate(dst / CFG)
            findings, _, _ = audit(dst)
            cases.append((name, bool(findings),
                          findings[0][:110] if findings else "SEM FINDING"))

    def flip_seed(cfg):
        p = cfg / SEED
        p.write_text(p.read_text().replace(
            "\nCONFIG_INPUT=y\n", "\n# CONFIG_INPUT is not set\n", 1))

    def reorder_seed(cfg):
        p = cfg / SEED
        lines = p.read_text().splitlines(keepends=True)
        lines[-1], lines[-2] = lines[-2], lines[-1]
        p.write_text("".join(lines))

    def frag_only(cfg):
        with open(cfg / "rodin-73-usb.config", "a") as fh:
            fh.write("CONFIG_RODIN_MUTANTE_DRIFT=y\n")

    def frag_diverge(cfg):
        p = cfg / "rodin-73-usb.config"
        p.write_text(p.read_text().replace(
            "\nCONFIG_USB=y\n", "\n# CONFIG_USB is not set\n", 1))

    def defconfig_sem_regen(cfg):
        with open(cfg / DEFCONFIG, "a") as fh:
            fh.write("CONFIG_RODIN_MUTANTE_DRIFT=y\n")

    def dup_defconfig(cfg):
        with open(cfg / DEFCONFIG, "a") as fh:
            fh.write("CONFIG_INPUT=y\n")

    def gpu_pin_deletado(cfg):
        # Delecao consistente nos 3 espelhos + seed regerado: so o
        # REQUIRED_PINS pega (antes passava limpo).
        for name in (DEFCONFIG, SEED, "rodin-73-display-touch.config"):
            p = cfg / name
            p.write_text("".join(
                line for line in p.read_text().splitlines(keepends=True)
                if "CONFIG_DRM_PANTHOR" not in line
                and "CONFIG_DRM_PANFROST" not in line))
        entries = parse((cfg / DEFCONFIG).read_text(), DEFCONFIG, [])
        (cfg / SEED).write_text(render_seed(entries))

    def pinned_off_deletado(cfg):
        # Delecao consistente dos PINNED_OFF (menos GPU, ja coberta
        # acima) de defconfig+seed+fragmentos, seed regerado: so o
        # REQUIRED_PINS pega (antes passava neste regen).
        syms = ("CONFIG_INPUT_RODIN_FINGERPRINT",
                "CONFIG_RODIN_CONNSYS_NMEA",
                "CONFIG_SND_SOC_AW882XX_AMP_RODIN",
                "CONFIG_SND_SOC_MT6899_MT6363_RODIN",
                "CONFIG_SND_SOC_MT6368_CODEC_RODIN",
                "CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899",
                "CONFIG_RODIN_MT6899_SENSORS",
                "CONFIG_RODIN_MT6899_USB",
                "CONFIG_SCSI_UFS_MT6899_GATE")
        names = [DEFCONFIG, SEED] + sorted(
            p.name for p in cfg.glob("rodin-73-*.config"))
        for name in names:
            p = cfg / name
            p.write_text("".join(
                line for line in p.read_text().splitlines(keepends=True)
                if not any(sym in line for sym in syms)))
        entries = parse((cfg / DEFCONFIG).read_text(), DEFCONFIG, [])
        (cfg / SEED).write_text(render_seed(entries))

    def panfrost_ligado(cfg):
        for name in (DEFCONFIG, "rodin-73-display-touch.config"):
            p = cfg / name
            p.write_text(p.read_text().replace(
                "# CONFIG_DRM_PANFROST is not set",
                "CONFIG_DRM_PANFROST=m", 1))
        entries = parse((cfg / DEFCONFIG).read_text(), DEFCONFIG, [])
        (cfg / SEED).write_text(render_seed(entries))

    def allowlist_fragmento_errado(cfg):
        with open(cfg / "rodin-73-usb.config", "a") as fh:
            fh.write("# CONFIG_MTK_CCCI_MT6899 is not set\n")

    def allowlist_sumiu(cfg):
        p = cfg / "rodin-73-modem-ccci-skeleton.config"
        p.write_text("".join(
            line for line in p.read_text().splitlines(keepends=True)
            if "CONFIG_MTK_CCCI_MT6899" not in line))

    mutant("mutante-seed-editado-a-mao", flip_seed)
    mutant("mutante-seed-reordenado", reorder_seed)
    mutant("mutante-fragmento-so-no-fragmento", frag_only)
    mutant("mutante-fragmento-divergente", frag_diverge)
    mutant("mutante-defconfig-sem-regen", defconfig_sem_regen)
    mutant("mutante-defconfig-duplicado", dup_defconfig)
    mutant("mutante-gpu-pin-deletado-consistente", gpu_pin_deletado)
    mutant("mutante-pinned-off-deletado-consistente",
           pinned_off_deletado)
    mutant("mutante-panfrost-ligado", panfrost_ligado)
    mutant("mutante-allowlist-fragmento-errado",
           allowlist_fragmento_errado)
    mutant("mutante-allowlist-sumiu", allowlist_sumiu)
    def quase_not_set(cfg):
        with open(cfg / "rodin-73-usb.config", "a") as fh:
            fh.write("#CONFIG_INPUT is not set\n")

    def fonte_desconhecida(cfg):
        (cfg / "rodin-74-extra.config").write_text(
            "# CONFIG_INPUT is not set\n")

    def sem_newline_final(cfg):
        # So o \n final some: parse/seed identicos, mas kconfig e
        # o `while read` do mini-build descartam a ultima linha
        # (pin fail-closed SCSI_UFS_MT6899_GATE=n).
        p = cfg / DEFCONFIG
        p.write_text(p.read_text().rstrip("\n"))

    mutant("mutante-sem-newline-final", sem_newline_final)
    mutant("mutante-quase-not-set", quase_not_set)
    mutant("mutante-fonte-desconhecida", fonte_desconhecida)
    ok = True
    for name, caught, detail in cases:
        ok &= caught
        print(f"{'PASS' if caught else 'FAIL'} {name}: "
              f"{'pego' if caught else 'ESCAPOU'} ({detail})")
    print(f"self-test: {sum(c[1] for c in cases)}/{len(cases)} "
          f"mutantes de drift pegos")
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--write", action="store_true",
                    help="regrava seed-off.config do defconfig")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.write:
            cfg = pathlib.Path(args.root) / CFG
            findings = []
            entries = parse((cfg / DEFCONFIG).read_text(),
                            DEFCONFIG, findings)
            if findings:
                for f in findings:
                    print(f"FAIL {f}")
                return 1
            generated = render_seed(entries)
            before = (cfg / SEED).read_text() \
                if (cfg / SEED).exists() else ""
            (cfg / SEED).write_text(generated)
            print(f"{SEED}: {'regravado' if before != generated else 'ja estava gerado (diff vazio)'} "
                  f"({generated.count(chr(10))} linhas, "
                  f"{len(entries)} simbolos)")
        findings, stats, _ = audit(args.root)
    except OSError as e:
        print(f"ERRO IO: {e}", file=sys.stderr)
        return 2
    for f in findings:
        print(f"FAIL {f}")
    if stats:
        print(f"defconfig={stats['defconfig_syms']} simbolos, "
              f"seed-off gerado={stats['seed_lines']} linhas, "
              f"fragmentos={stats['fragments']} "
              f"({stats['fragment_syms']} simbolos, "
              f"{stats['only_fragment']} so-no-fragmento)")
    print("PASS regen fonte-unica (seed-off==gerado, fragmentos "
          "espelhados; sem regen Kconfig real: ver limite)"
          if not findings else
          f"FAIL regen fonte-unica: {len(findings)} finding(s)")
    if findings:
        return 1
    if args.self_test and not self_test(args.root):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
