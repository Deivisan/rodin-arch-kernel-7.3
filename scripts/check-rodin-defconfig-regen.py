#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate fonte-unica defconfig rodin (lane07 noite-2242, base 8244830). HW=0.

Fecha o furo medido nos checkers existentes: seed-off.config e o 2o
espelho (2024 simbolos), mas check-defconfig-fonte-unica.py nao o le e
check-rodin-defconfig-roundtrip.py so confere o subconjunto SND_SOC.
Mutante CONFIG_INPUT=y->not-set so no seed-off PASSAVA nos dois.

Este gate FAIL (exit 1) se:
  1. != 1 arquivo *_defconfig em arch/arm64/configs (dupla fonte);
  2. duplicado/conflito/malformado/CONFIG_X=n literal em defconfig,
     seed-off ou fragmento rodin-73-*.config;
  3. fragmento diverge do defconfig ou de outro fragmento;
  4. seed-off diverge do defconfig em simbolo comum, tem simbolo que
     o defconfig nao tem (fonte paralela) OU falta simbolo do
     defconfig (espelho furado: seed e gerado do defconfig, canon
     medido 2080=2080 e so-no-defconfig=[] em 9ef92e8; a tolerancia
     antiga p/ CONFIG_MTK_WIFI_BT_MT6899=n ficou obsoleta quando o
     simbolo entrou no seed, e remover CONFIG_INPUT=y so do seed
     PASSAVA neste gate -- lote 0390).
  5. idempotencia estrutural parse->serializa->parse->serializa quebra.
  6. simbolo so-no-fragmento fora da allowlist fragment-only = drift
     FAIL; allowlist (FOCALTECH_TOUCH bogus, CCCI skeleton, espelho
     de regen-rodin-defconfig.py) exige =n no fragmento e AUSENTE do
     defconfig/seed (dobrar derruba modem/display checkers).
  7. pins off PINNED_OFF =n no defconfig E em fragmento; ausente/=y/=m
     FAIL (GPU skeleton era o unico obj- rodin sem pin, 0142/09).

  8. parser unico rodin_defconfig_parse.py: quase-not-set, valor
     fora da gramatica Kconfig e arquivo-fonte fora do canon em
     arch/arm64/configs/ = FAIL (antes passavam/invisiveis).
  9. fonte alias (symlink/hardlink/nao-regular em configs/) = FAIL:
     seed->defconfig torna o espelho tautologico e fragmento->
     outro fragmento apaga o conteudo dele, ambos PASSAVAM sem
     alarme (lote 0417); espelho tem de ser arquivo independente.
REGEN real (olddefconfig->savedefconfig) NAO e provado aqui: exige
Makefile/Kconfig/scripts/kconfig da arvore pinada 7.3.11, ausentes
neste repo (overlay). O gate reporta REGEN=BLOCKED SEMPRE (este
gate nunca executa o regen): arquivo-stub vazio de Makefile/Kconfig/
conf.c nao apaga o BLOCKED nem vira prova de regen (lote 0390).
Exit: 0 fonte-unica PASS, 1 FAIL, 2 IO.
Uso: scripts/check-rodin-defconfig-regen.py [--root .] [--self-test]
"""
import argparse
import contextlib
import io
import os
import pathlib
import shutil
import stat
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from rodin_defconfig_parse import parse, serialize, unknown_sources  # noqa: E402

CFG = "arch/arm64/configs"

# Pins off nas duas fontes (noite-0242/03 sobre 4ef2fd6, HW=0). CCCI
# NAO entra: canon fragment-only (ver FRAGMENT_ONLY_OFF).
PINNED_OFF = (
    "CONFIG_RODIN_MT6899_GPU",
    "CONFIG_INPUT_RODIN_FINGERPRINT",
    "CONFIG_RODIN_CONNSYS_NMEA",
    "CONFIG_SND_SOC_AW882XX_AMP_RODIN",
    "CONFIG_SND_SOC_MT6899_MT6363_RODIN",
    "CONFIG_SND_SOC_MT6368_CODEC_RODIN",
    "CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899",
    "CONFIG_RODIN_MT6899_SENSORS",
    "CONFIG_RODIN_MT6899_USB",
    "CONFIG_SCSI_UFS_MT6899_GATE",
)
FRAGMENT_ONLY_OFF = (
    "CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH",
    "CONFIG_MTK_CCCI_MT6899",
    "CONFIG_WLAN",
)


def audit(root):
    root = pathlib.Path(root)
    cfg = root / CFG
    findings = unknown_sources(p.name for p in cfg.glob("*"))
    seen_inode = {}
    for p in sorted(cfg.glob("*")):
        st = p.lstat()
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
            findings.append(f"fonte-alias arch/arm64/configs/{p.name}: "
                            f"symlink/nao-regular (espelho tem de ser "
                            f"arquivo independente; alias torna a "
                            f"conferencia tautologica e pode apontar "
                            f"para fora da arvore)")
        elif (st.st_dev, st.st_ino) in seen_inode:
            findings.append(f"fonte-alias arch/arm64/configs/{p.name}: "
                            f"hardlink de "
                            f"{seen_inode[(st.st_dev, st.st_ino)]} "
                            f"(mesmo inode; espelho tautologico)")
        else:
            seen_inode[(st.st_dev, st.st_ino)] = p.name
    if any(f.startswith("fonte-alias") for f in findings):
        # Nao ler atraves do alias: alem de tautologico, symlink
        # para /dev/zero travaria a leitura e para fora da arvore
        # importaria fonte sem dono.
        return findings, {}
    defconfigs = sorted(p.name for p in cfg.glob("*_defconfig"))
    if defconfigs != ["rodin_defconfig"]:
        findings.append(f"dupla-fonte: *_defconfig={defconfigs} "
                        f"(esperado ['rodin_defconfig'])")
        return findings, {}
    entries = parse((cfg / "rodin_defconfig").read_text(),
                    "rodin_defconfig", findings)
    defc = dict(entries)
    canon1 = serialize(entries)
    f2 = []
    if canon1 != serialize(parse(canon1, "canonico", f2)) or f2:
        findings.append(f"idempotencia: 2a passagem diverge {f2}")

    seed = dict(parse((cfg / "seed-off.config").read_text(),
                      "seed-off.config", findings))
    for sym in sorted(set(seed) & set(defc)):
        if seed[sym] != defc[sym]:
            findings.append(f"seed-off: divergencia {sym}={seed[sym]} "
                            f"vs rodin_defconfig ={defc[sym]}")
    for sym in sorted(set(seed) - set(defc)):
        findings.append(f"seed-off: simbolo sem defconfig {sym}="
                        f"{seed[sym]} (fonte paralela)")
    for sym in sorted(set(defc) - set(seed)):
        findings.append(f"seed-off: simbolo do defconfig ausente "
                        f"{sym}={defc[sym]} (espelho furado; seed e "
                        f"gerado do defconfig, omissao nao decide)")

    frag_owner, only_frag = {}, []
    frags = sorted(cfg.glob("rodin-73-*.config"))
    for frag in frags:
        for sym, val in parse(frag.read_text(), frag.name, findings):
            if sym in defc and defc[sym] != val:
                findings.append(f"{frag.name}: divergencia {sym}={val} "
                                f"vs rodin_defconfig ={defc[sym]}")
            if sym in frag_owner and frag_owner[sym][1] != val:
                findings.append(f"{frag.name}: divergencia {sym}={val} "
                                f"vs {frag_owner[sym][0]} "
                                f"={frag_owner[sym][1]}")
            frag_owner.setdefault(sym, (frag.name, val))
            if sym not in defc:
                only_frag.append(f"{sym}@{frag.name}")
                if sym not in FRAGMENT_ONLY_OFF or val != "n":
                    findings.append(
                        f"drift {frag.name}: {sym}={val} so-no-fragmento "
                        f"fora da allowlist fragment-only-off")
    for sym in PINNED_OFF:
        if defc.get(sym) != "n":
            findings.append(f"pin-off {sym}: rodin_defconfig="
                            f"{defc.get(sym, 'AUSENTE')} (esperado n, HW=0)")
        if frag_owner.get(sym, (None, None))[1] != "n":
            findings.append(f"pin-off {sym}: fragmento="
                            f"{frag_owner.get(sym, (None, 'AUSENTE'))[1]} "
                            f"(esperado n em fragmento, HW=0)")
    for sym in FRAGMENT_ONLY_OFF:
        if sym in defc or sym in seed:
            findings.append(f"fragment-only {sym}: presente no "
                            f"defconfig/seed (indevido; canon so no "
                            f"fragmento =n, HW=0)")
        if frag_owner.get(sym, (None, None))[1] != "n":
            findings.append(f"fragment-only {sym}: fragmento="
                            f"{frag_owner.get(sym, (None, 'AUSENTE'))[1]} "
                            f"(esperado n, HW=0)")
    stats = {"defconfig_syms": len(defc),
             "y": sum(v == "y" for v in defc.values()),
             "m": sum(v == "m" for v in defc.values()),
             "n": sum(v == "n" for v in defc.values()),
             "other": sum(v not in "ymn" for v in defc.values()),
             "seed_syms": len(seed),
             "only_defconfig": sorted(set(defc) - set(seed)),
             "fragments": len(frags),
             "fragment_syms": len(frag_owner),
             "only_fragment": len(only_frag)}
    return findings, stats


def regen_blocked(root):
    root = pathlib.Path(root)
    missing = [p for p in ("Makefile", "Kconfig", "arch/arm64/Kconfig",
                           "scripts/kconfig/conf.c")
               if not (root / p).exists()]
    return missing


def self_test(root):
    base = pathlib.Path(root)
    cases = []

    def mutant(name, mutate):
        with tempfile.TemporaryDirectory() as td:
            dst = pathlib.Path(td)
            shutil.copytree(base / CFG, dst / CFG)
            mutate(dst / CFG)
            findings, _ = audit(dst)
            cases.append((name, bool(findings),
                          findings[0] if findings else "SEM FINDING"))

    def flip_seed(cfg):
        p = cfg / "seed-off.config"
        p.write_text(p.read_text().replace(
            "\nCONFIG_INPUT=y\n", "\n# CONFIG_INPUT is not set\n", 1))

    def seed_only(cfg):
        with open(cfg / "seed-off.config", "a") as fh:
            fh.write("CONFIG_RODIN_MUTANTE_SEED=y\n")

    def second_defconfig(cfg):
        (cfg / "rodin2_defconfig").write_text("CONFIG_INPUT=y\n")

    def frag_diverge(cfg):
        with open(cfg / "rodin-73-usb.config", "a") as fh:
            fh.write("# CONFIG_INPUT is not set\n")

    def dup_defconfig(cfg):
        with open(cfg / "rodin_defconfig", "a") as fh:
            fh.write("CONFIG_INPUT=y\n")

    mutant("mutante-seed-off-divergente", flip_seed)
    mutant("mutante-seed-off-simbolo-paralelo", seed_only)
    mutant("mutante-segundo-defconfig", second_defconfig)
    mutant("mutante-fragmento-divergente", frag_diverge)
    def sem_pin_gpu(cfg):
        p = cfg / "rodin_defconfig"
        p.write_text(p.read_text().replace(
            "# CONFIG_RODIN_MT6899_GPU is not set\n", "", 1))
        s = cfg / "seed-off.config"
        s.write_text(s.read_text().replace(
            "# CONFIG_RODIN_MT6899_GPU is not set\n", "", 1))

    def gpu_fragmento_m(cfg):
        p = cfg / "rodin-73-gpu-panthor.config"
        p.write_text(p.read_text().replace(
            "# CONFIG_RODIN_MT6899_GPU is not set",
            "CONFIG_RODIN_MT6899_GPU=m", 1))

    def mirror_removido(cfg):
        p = cfg / "rodin_defconfig"
        p.write_text(p.read_text().replace(
            "# CONFIG_SND_SOC_AW882XX_AMP_RODIN is not set\n", "", 1))
        s = cfg / "seed-off.config"
        s.write_text(s.read_text().replace(
            "# CONFIG_SND_SOC_AW882XX_AMP_RODIN is not set\n", "", 1))

    def ccci_no_defconfig(cfg):
        with open(cfg / "rodin_defconfig", "a") as fh:
            fh.write("# CONFIG_MTK_CCCI_MT6899 is not set\n")

    mutant("mutante-defconfig-duplicado", dup_defconfig)
    mutant("mutante-sem-pin-gpu", sem_pin_gpu)
    mutant("mutante-gpu-fragmento-m", gpu_fragmento_m)
    mutant("mutante-mirror-removido", mirror_removido)
    mutant("mutante-ccci-no-defconfig", ccci_no_defconfig)

    def sem_pin_sensores(cfg):
        for name in ("rodin_defconfig", "seed-off.config"):
            p = cfg / name
            p.write_text(p.read_text().replace(
                "# CONFIG_RODIN_MT6899_SENSORS is not set\n", "", 1))

    def usb_fragmento_m(cfg):
        p = cfg / "rodin-73-usb.config"
        p.write_text(p.read_text().replace(
            "# CONFIG_RODIN_MT6899_USB is not set",
            "CONFIG_RODIN_MT6899_USB=m", 1))

    def ufs_gate_fragmento_removido(cfg):
        p = cfg / "rodin-73-ufs-mt6899.config"
        p.write_text(p.read_text().replace(
            "# CONFIG_SCSI_UFS_MT6899_GATE is not set\n", "", 1))

    mutant("mutante-sem-pin-sensores", sem_pin_sensores)
    mutant("mutante-usb-fragmento-m", usb_fragmento_m)
    mutant("mutante-ufs-gate-sem-fragmento",
           ufs_gate_fragmento_removido)
    def quase_not_set(cfg):
        with open(cfg / "rodin-73-usb.config", "a") as fh:
            fh.write("# CONFIG_INPUT is not set \n")

    def fonte_desconhecida(cfg):
        (cfg / "extra.config").write_text("CONFIG_INPUT=y\n")

    mutant("mutante-quase-not-set", quase_not_set)
    mutant("mutante-fonte-desconhecida", fonte_desconhecida)

    def seed_symlink(cfg):
        (cfg / "seed-off.config").unlink()
        os.symlink("rodin_defconfig", cfg / "seed-off.config")

    def fragmento_symlink(cfg):
        (cfg / "rodin-73-alsa-ext.config").unlink()
        os.symlink("rodin-73-usb.config",
                   cfg / "rodin-73-alsa-ext.config")

    def seed_hardlink(cfg):
        (cfg / "seed-off.config").unlink()
        os.link(cfg / "rodin_defconfig", cfg / "seed-off.config")

    mutant("mutante-seed-symlink-defconfig", seed_symlink)
    mutant("mutante-fragmento-symlink", fragmento_symlink)
    mutant("mutante-seed-hardlink-defconfig", seed_hardlink)

    def seed_sem_simbolo(cfg):
        p = cfg / "seed-off.config"
        p.write_text(p.read_text().replace(
            "\nCONFIG_INPUT=y\n", "\n", 1))

    mutant("mutante-seed-sem-simbolo-defconfig", seed_sem_simbolo)
    # Stub de arvore nao apaga o REGEN=BLOCKED: este gate nunca roda
    # olddefconfig->savedefconfig, presenca de arquivo nao e prova.
    with tempfile.TemporaryDirectory() as td:
        dst = pathlib.Path(td)
        shutil.copytree(base / CFG, dst / CFG)
        (dst / "scripts/kconfig").mkdir(parents=True)
        for rel in ("Makefile", "Kconfig", "arch/arm64/Kconfig",
                    "scripts/kconfig/conf.c"):
            (dst / rel).write_text("")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["--root", str(dst)])
        blocked = "REGEN=BLOCKED" in buf.getvalue()
        cases.append(("mutante-stub-arvore-regen", rc == 0 and blocked,
                      "REGEN=BLOCKED mantido com stubs"
                      if blocked else "BLOCKED sumiu com stubs"))
    ok = True
    for name, failed_as_expected, detail in cases:
        ok &= failed_as_expected
        print(f"{'PASS' if failed_as_expected else 'FAIL'} {name}: "
              f"gate {'reprovou' if failed_as_expected else 'APROVOU'} "
              f"({detail})")
    print(f"self-test: {sum(c[1] for c in cases)}/{len(cases)} "
          f"mutantes reprovados")
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    try:
        findings, stats = audit(args.root)
    except OSError as e:
        print(f"ERRO IO: {e}", file=sys.stderr)
        return 2
    for f in findings:
        print(f"FAIL {f}")
    if stats:
        print(f"defconfig={stats['defconfig_syms']} simbolos "
              f"(y={stats['y']} m={stats['m']} n={stats['n']} "
              f"outros={stats['other']}), seed-off="
              f"{stats['seed_syms']}, so-no-defconfig="
              f"{stats['only_defconfig']}, fragmentos="
              f"{stats['fragments']} ({stats['fragment_syms']} "
              f"simbolos, so-no-fragmento={stats['only_fragment']})")
    missing = regen_blocked(args.root)
    if missing:
        print(f"REGEN=BLOCKED olddefconfig->savedefconfig: ausentes "
              f"{missing} (arvore pinada 7.3.11 nao esta neste repo)")
    else:
        print("REGEN=BLOCKED olddefconfig->savedefconfig: arquivos "
              "presentes mas regen NAO executado neste gate "
              "(presenca/stub nao e prova de regen)")
    print("PASS fonte-unica (defconfig+seed-off+fragmentos, sem DEBT)"
          if not findings else
          f"FAIL fonte-unica: {len(findings)} finding(s)")
    if findings:
        return 1
    if args.self_test and not self_test(args.root):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
