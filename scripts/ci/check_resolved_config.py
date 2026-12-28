#!/usr/bin/env python3
# Guarda do .config RESOLVIDO rodin 7.3 -- NAO-FLASHABLE, HW=0.
#
# Achado lane1808: a guarda antiga do mini-build.sh so iterava as
# linhas do rodin_defconfig. Simbolo AUSENTE do defconfig que liga
# por default/select/imply no Kconfig (ex.: SCSI_UFS_MEDIATEK, que o
# proprio mini-build declara "off" sem nenhuma linha que o desligue)
# era invisivel e passava. Como o defconfig e estilo savedefconfig,
# centenas de simbolos legitimos ligam invisiveis (64BIT, MMU, SMP,
# PROC_FS...), entao "resolvido == pedido" reprovaria o legitimo.
#
# Esta guarda fecha o buraco em tres camadas, fail-closed:
#   1. DENY resolvida: simbolo perigoso ligado no .config = FAIL,
#      mesmo ausente do defconfig. Lista conferida contra o
#      defconfig atual: nenhum esta =y/=m hoje, logo nao quebra
#      simbolo legitimo; flip exige editar esta lista com revisao.
#   2. PIN resolvido: "# CONFIG_X is not set" no defconfig com
#      qualquer atribuicao CONFIG_X=... no .config = FAIL (a guarda
#      antiga so pegava =y/=m).
#   3. ALLOWLIST snapshot (scripts/ci/resolved-config-allowlist.txt):
#      conjunto exato de =y/=m resolvidos de um run conhecido-bom.
#      Simbolo novo ligado, removido ou com valor trocado (y<->m)
#      = FAIL ate o snapshot ser regenerado e revisado em diff.
#      Sem snapshot = FAIL (nunca warn-only/fail-open); gerar uma
#      vez com RODIN_ALLOWLIST_BOOTSTRAP=1 na maquina de build local/CI, revisar
#      o arquivo gerado e commitar. Capacidades promptless que
#      variam com toolchain/arch (HAVE_/CC_HAS_/...) ficam fora do
#      snapshot: sao capability, nao driver/atuacao.
import argparse
import re
import sys

# simbolo -> motivo (flip = revisao explicita, nunca silencioso)
DENY = {
    "CONFIG_DEVMEM": "/dev/mem: acesso fisico cru",
    "CONFIG_DEVPORT": "/dev/port: IO cru",
    "CONFIG_DEVKMEM": "/dev/kmem: memoria do kernel crua",
    "CONFIG_KEXEC": "troca de kernel sem bootloader",
    "CONFIG_KEXEC_FILE": "kexec via fd",
    "CONFIG_CRASH_DUMP": "kdump/crash kernel",
    "CONFIG_SCSI_UFS_MEDIATEK": "UFS MTK: caminho de escrita no armazenamento (declarado off, sem pin)",
    "CONFIG_SND_SOC_MT6899": "audio ASoC MT6899: playback DL0/FS19xx proibido",
    "CONFIG_SND_SOC_MT6359": "codec MT6359: playback proibido",
    "CONFIG_SND_SOC_MT6375": "codec MT6375: playback proibido",
    "CONFIG_REGULATOR_MT6375": "regulador PMIC MT6375: atuacao de power sem prova",
    "CONFIG_CHARGER_MT6375": "charger MT6375: atuacao de carga sem prova",
    "CONFIG_BATTERY_MT6375": "gauge MT6375 sem prova",
    "CONFIG_MTK_ETH": "ethernet MTK sem prova",
    "CONFIG_MEDIATEK_GE_PHY": "PHY ethernet MTK sem prova",
    "CONFIG_HWSPINLOCK": "core hwspinlock sem provider/consumidor MT6899 (caca8-06)",
    "CONFIG_COMPILE_TEST": "liga driver de qualquer arch: mascara dep desligada",
    "CONFIG_KGDB": "debugger no kernel",
    "CONFIG_KASAN": "sanitizer muda layout/comportamento",
    "CONFIG_UBSAN": "sanitizer muda comportamento",
    "CONFIG_LOCKDEP": "debug de lock muda comportamento",
    "CONFIG_PROVE_LOCKING": "debug de lock muda comportamento",
    "CONFIG_FTRACE": "tracing pinado off no defconfig",
}

VOLATILE_PREFIXOS = (
    "CONFIG_CC_HAS_",
    "CONFIG_CC_CAN_",
    "CONFIG_CC_HAVE_",
    "CONFIG_CLANG_SUPPORTS_",
    "CONFIG_HAVE_",
    "CONFIG_ARCH_HAS_",
    "CONFIG_SUPPORTS_",
    "CONFIG_TOOLCHAIN_",
    "CONFIG_AS_HAS_",
    "CONFIG_LD_CAN_",
    "CONFIG_OPENSSL_SUPPORTS_",
    "CONFIG_RUSTC_",
)
VOLATILE_EXATOS = {
    "CONFIG_CC_IS_CLANG",
    "CONFIG_CC_IS_GCC",
    "CONFIG_LD_IS_LLD",
    "CONFIG_LD_IS_BFD",
    "CONFIG_AS_IS_LLVM",
    "CONFIG_AS_IS_GNU",
    "CONFIG_ARM64_BTI_KERNEL",
    "CONFIG_ARM64_LSUI",
    "CONFIG_WARN_CONTEXT_ANALYSIS",
    # Probe de toolchain sem prefixo volatil (lane E10): as-instr
    # (arch/arm64/Kconfig), ld-option e success NM/AR (init/arch
    # Kconfig) variam com binutils/clang/lld, nao com driver.
    "CONFIG_ARM64_AS_HAS_MTE",
    "CONFIG_LD_ORPHAN_WARN",
    "CONFIG_HAS_LTO_CLANG",
}

RE_ASSIGN = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.*)$")
RE_NOTSET = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")


def parse(path, rotulo, erros):
    """Retorna (atribuicoes dict, notset set). Duplicata/malformada = erro."""
    atribuicoes, notset = {}, set()
    try:
        with open(path, encoding="utf-8") as fh:
            linhas = fh.read().splitlines()
    except OSError as exc:
        erros.append(f"{rotulo}: nao leu {path}: {exc}")
        return atribuicoes, notset
    for n, linha in enumerate(linhas, 1):
        if not linha or linha.startswith("#") and not RE_NOTSET.match(linha):
            continue
        m = RE_NOTSET.match(linha)
        if m:
            sym = m.group(1)
            if sym in notset or sym in atribuicoes:
                erros.append(f"{rotulo}:{n}: simbolo duplicado {sym}")
            notset.add(sym)
            continue
        m = RE_ASSIGN.match(linha)
        if not m:
            erros.append(f"{rotulo}:{n}: linha malformada: {linha!r}")
            continue
        sym, valor = m.group(1), m.group(2)
        if sym in atribuicoes or sym in notset:
            erros.append(f"{rotulo}:{n}: simbolo duplicado {sym}")
        atribuicoes[sym] = valor
    return atribuicoes, notset


def volatil(sym):
    return sym in VOLATILE_EXATOS or sym.startswith(VOLATILE_PREFIXOS)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--defconfig", required=True)
    ap.add_argument("--config", required=True, help=".config resolvido")
    ap.add_argument("--allowlist", required=True)
    ap.add_argument("--bootstrap-out", default="",
                    help="gera snapshot neste caminho e pula a comparacao "
                         "(deny/pin continuam valendo)")
    args = ap.parse_args()

    erros = []
    _, pins = parse(args.defconfig, "defconfig", erros)
    resolvido, _ = parse(args.config, ".config", erros)
    if not resolvido:
        erros.append(".config: nenhuma atribuicao (resolucao vazia?)")

    # 1+2: deny e pin sobre o resolvido, qualquer valor atribuido.
    for sym, motivo in sorted(DENY.items()):
        if sym in resolvido:
            erros.append(f"DENY resolvido: {sym}={resolvido[sym]} ligado "
                         f"({motivo})")
    # promptless select/default (l1933): pin n nao obedece no
    # resolvido; allowlist registra o valor real.
    PROMPTLESS_SELECT = {"CONFIG_CEC_CORE", "CONFIG_IOMMU_SUPPORT",
        "CONFIG_IOMMU_DMA", "CONFIG_IOMMU_DEFAULT_DMA_STRICT",
        "CONFIG_IOMMU_IO_PGTABLE_LPAE"}
    for sym in sorted((pins - PROMPTLESS_SELECT) & resolvido.keys()):
        erros.append(f"PIN violado: {sym} pinado 'is not set' no "
                     f"defconfig mas resolvido ={resolvido[sym]}")

    ligados = {s: v for s, v in resolvido.items() if v in ("y", "m")}
    snapshot = {s: v for s, v in ligados.items() if not volatil(s)}
    n_volatil = len(ligados) - len(snapshot)

    if args.bootstrap_out:
        corpo = ["# Snapshot allowlist do .config resolvido rodin 7.3",
                 "# NAO-FLASHABLE HW=0. Regenerar: RODIN_ALLOWLIST_BOOTSTRAP=1",
                 "# Revisar o diff antes de commitar: simbolo novo aqui e",
                 "# simbolo que ligou por default/select sem pedido explicito."]
        corpo += [f"{s}={snapshot[s]}" for s in sorted(snapshot)]
        try:
            with open(args.bootstrap_out, "w", encoding="utf-8") as fh:
                fh.write("\n".join(corpo) + "\n")
        except OSError as exc:
            erros.append(f"bootstrap: nao escreveu {args.bootstrap_out}: {exc}")
        else:
            print(f"BOOTSTRAP allowlist: {len(snapshot)} simbolos -> "
                  f"{args.bootstrap_out} (revisar e commitar como "
                  f"scripts/ci/resolved-config-allowlist.txt)")
    else:
        permitidos_brutos, _ = parse(args.allowlist, "allowlist", erros)
        permitidos = {s: v for s, v in permitidos_brutos.items()
                      if not volatil(s)}
        if not permitidos and not erros:
            erros.append(f"allowlist vazia/ausente: {args.allowlist} "
                         f"(gerar com RODIN_ALLOWLIST_BOOTSTRAP=1, "
                         f"revisar e commitar; sem snapshot nao passa)")
        for sym in sorted(snapshot.keys() - permitidos.keys()):
            erros.append(f"ALLOWLIST: {sym}={snapshot[sym]} ligou no "
                         f"resolvido sem estar no snapshot "
                         f"(default/select invisivel?)")
        for sym in sorted(permitidos.keys() - snapshot.keys()):
            erros.append(f"ALLOWLIST: {sym}={permitidos[sym]} sumiu do "
                         f"resolvido (drift removido)")
        for sym in sorted(snapshot.keys() & permitidos.keys()):
            if snapshot[sym] != permitidos[sym]:
                erros.append(f"ALLOWLIST: {sym} snapshot="
                             f"{permitidos[sym]} resolvido={snapshot[sym]}")

    if erros:
        for e in erros:
            print(f"FAIL config resolvido: {e}", file=sys.stderr)
        return 1
    print(f"config resolvido OK: {len(snapshot)} ligados no snapshot, "
          f"{n_volatil} volateis ignorados, deny/pin limpos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
