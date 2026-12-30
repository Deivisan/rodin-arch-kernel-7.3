#!/usr/bin/env python3
# LED/backlight estrangeiro fora do rodin: fail-closed. NAO-FLASHABLE.
# Lane 1897 (residual da 1828, base 7f75f7fab999): a 1828 pinava so o
# rodin_defconfig. Furos novos fechados aqui:
#  1. seed-off.config e o espelho declarado do defconfig e a fonte de
#     regeneracao (olddefconfig->savedefconfig): pin so no defconfig
#     ressuscitava os 7 =m na regeneracao, sem checker olhar o seed.
#  2. Fragmentos arch/arm64/configs/*.config nao eram varridos: um
#     merge de fragmento com =m sobrescreve o pin off do defconfig.
#  3. default/select: pin apagado + simbolo com default/select liga
#     no .config resolvido sem linha no defconfig p/ o mini-build
#     reprovar; o modo --resolved confere o .config pos-olddefconfig.
#  4. Substring: o checker da 1828 usava `sym in line`, entao um
#     comentario citando o simbolo (ou CONFIG_X_EXTRA) virava
#     "malformado". Aqui o token e exato: comentario livre e simbolo
#     com sufixo nao contam; linha CONFIG_ do simbolo exato fora do
#     formato canonico reprova.
# O rodin (MT6899) so tem o AW21024 (no disabled; lane 1773 cuida
# dele, este checker NAO o exige nem o proibe). Genericos com uso
# possivel (LEDS_GPIO/PWM/SYSCON, triggers, BACKLIGHT_PWM/GPIO)
# ficam de fora de proposito.
# Uso: check-rodin-led-estrangeiro-disabled.py [--root DIR]
#      check-rodin-led-estrangeiro-disabled.py --resolved .config
import pathlib
import re
import sys

ESTRANGEIROS = (
    "CONFIG_LEDS_LM3692X",        # TI flash LED
    "CONFIG_LEDS_PCA9532",        # NXP I2C LED
    "CONFIG_LEDS_PWM_MULTICOLOR", # sem no pwm-leds multicolor rodin
    "CONFIG_SEG_LED_GPIO",        # display 7 segmentos
    "CONFIG_BACKLIGHT_QCOM_WLED", # Qualcomm WLED
    "CONFIG_BACKLIGHT_LP855X",    # TI backlight
    "CONFIG_CROS_KBD_LED_BACKLIGHT",  # Chromebook EC
)
# 3 espelhos com pin off obrigatorio x1: fonte, seed e fragmento.
ESPELHOS = (
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-led.config",
)
SET_RE = re.compile(r"^(CONFIG_[A-Z0-9_]+)=(\S*)$")
OFF_RE = re.compile(r"^# (CONFIG_[A-Z0-9_]+) is not set$")


def parse(text):
    """(dict simbolo->valor|'n', malformadas). Token exato: comentario
    livre e simbolo com sufixo nao sao o simbolo; duplicado e erro
    devolvido como malformada p/ nao mascarar o ultimo valor."""
    vals, bad = {}, []
    for line in text.splitlines():
        m = SET_RE.match(line)
        if m:
            sym, val = m.groups()
            if sym in vals:
                bad.append(f"{sym}: duplicado")
            vals[sym] = val
            continue
        m = OFF_RE.match(line)
        if m:
            sym = m.group(1)
            if sym in vals:
                bad.append(f"{sym}: duplicado")
            vals[sym] = "n"
            continue
        # Linha que tenta ser CONFIG_ de simbolo estrangeiro exato mas
        # fora do formato canonico (espaco, =n solto, #CONFIG_...) e
        # fail-open se ignorada: reprova. Comentario que so cita o
        # simbolo no meio do texto nao comeca com o token: ignora.
        for sym in ESTRANGEIROS:
            if re.match(rf"^#?\s*{sym}(?![A-Z0-9_])", line) and \
                    not line.startswith("# " + sym + " ") or \
                    re.match(rf"^#\s*{sym}\s+is not set\s+\S", line):
                bad.append(f"{sym}: linha malformada: {line!r}")
    return vals, bad


def check_text(text, pin_obrigatorio=True):
    vals, fails = parse(text)
    for sym in ESTRANGEIROS:
        val = vals.get(sym)
        if val is None:
            if pin_obrigatorio:
                fails.append(f"{sym}: pin 'is not set' ausente")
        elif val != "n":
            fails.append(f"{sym} ligado estrangeiro: ={val}")
    return fails


def check_root(root):
    fails = []
    cfgdir = root / "arch/arm64/configs"
    if not cfgdir.is_dir():
        return [f"configs ausente: {cfgdir}"]
    for rel in ESPELHOS:
        path = root / rel
        if not path.is_file():
            fails.append(f"espelho ausente: {rel}")
            continue
        fails += [f"{rel}: {f}" for f in check_text(path.read_text())]
    # Fragmentos: nenhum pode ligar estrangeiro (pin nao exigido nos
    # demais; o fragmento LED ja e espelho acima). Varredura recursiva
    # de todo arquivo sob configs/, nao so *.config no topo: fragmento
    # em subdir, .cfg ou sem extensao tambem entra num merge_config,
    # entao o glob antigo era fail-open. Ilegivel/nao-regular reprova
    # em vez de derrubar o checker (traceback) ou passar despercebido.
    for path in sorted(cfgdir.rglob("*")):
        if path.is_dir() and not path.is_symlink():
            continue
        rel = path.relative_to(root).as_posix()
        if rel in ESPELHOS:
            continue
        if not path.is_file():
            fails.append(f"{rel}: nao-regular (symlink quebrado/FIFO?)")
            continue
        try:
            text = path.read_text()
        except (OSError, UnicodeDecodeError) as exc:
            fails.append(f"{rel}: ilegivel: {exc}")
            continue
        fails += [f"{rel}: {f}" for f in
                  check_text(text, pin_obrigatorio=False)]
    return fails


def main(argv):
    if argv[:1] == ["--resolved"]:
        if len(argv) != 2:
            print("uso: --resolved .config", file=sys.stderr)
            return 2
        path = pathlib.Path(argv[1])
        if not path.is_file():
            print(f"FAIL led-estrangeiro: .config ausente: {path}")
            return 1
        # Resolvido: default/select nao pode ter ressuscitado o chip;
        # ausente tambem e off (dep desligada omite a linha). Mas
        # ausente=off aprovava arquivo vazio/fragmento como se fosse
        # o .config pos-olddefconfig: o resolvido arm64 sempre traz
        # CONFIG_ARM64=y (mirrors/fragmentos savedefconfig nao
        # trazem), entao a sentinela e obrigatoria.
        try:
            text = path.read_text()
        except (OSError, UnicodeDecodeError) as exc:
            print(f"FAIL led-estrangeiro: resolvido ilegivel: {exc}")
            return 1
        fails = check_text(text, pin_obrigatorio=False)
        if not re.search(r"^CONFIG_ARM64=y$", text, re.M):
            fails.append("resolvido sem CONFIG_ARM64=y "
                         "(vazio/fragmento, nao e .config?)")
        modo = "resolvido (default/select)"
    else:
        # Aridade estrita: "--root" sem valor ou com argumento extra
        # caia no root padrao e passava (rc0) conferindo a arvore
        # errada; invocacao invalida e erro de uso (rc2), nunca PASS.
        if not argv:
            root = pathlib.Path(__file__).resolve().parent.parent
        elif argv[:1] == ["--root"] and len(argv) == 2:
            root = pathlib.Path(argv[1])
        else:
            print(f"uso invalido: {argv}", file=sys.stderr)
            return 2
        fails = check_root(root)
        modo = "3 espelhos + fragmentos"
    for f in fails:
        print(f"FAIL led-estrangeiro: {f}", file=sys.stderr)
    if fails:
        return 1
    print(f"led-estrangeiro OK ({modo}): {len(ESTRANGEIROS)} pins off, "
          "AW21024 fora do escopo (1773)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
