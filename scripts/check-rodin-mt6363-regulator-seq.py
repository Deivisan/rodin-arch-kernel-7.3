#!/usr/bin/env python3
# Fail-closed: sequencia power-on/off MT6363 (rodin 7.3, NAO-FLASHABLE HW=0).
# Vendor so define regulator-enable-ramp-delay (us, tempo ate tensao alvo)
# nos 35 rails com faixa; isink_load sem ramp. Nenhuma outra prop de
# sequencia (enable/off-on/settling/soft-start/pull-down/active-discharge/
# initial-mode/state-*) pode entrar sem fonte vendor + lane propria: o
# checker disabled pinnava ramp exato e allowlist de props (set +
# first-match), mas subno regulator-state-mem reusando nomes permitidos
# (allowed-modes/min-microvolt) escapava rc=0 e mudava a sequencia de
# suspend sem fonte vendor. Este gate fecha isso.
# Uso: check_mt6363_seq.py [fragment.dtsi]
import pathlib, re, sys
SEQ_FORBIDDEN = ("regulator-enable-delay", "regulator-off-on-delay",
    "regulator-ramp-delay", "regulator-settling-time", "regulator-soft-start",
    "regulator-pull-down", "regulator-active-discharge",
    "regulator-initial-mode", "regulator-state-", "regulator-on-in-suspend",
    "regulator-off-in-suspend", "regulator-always-on", "regulator-boot-on")
def main():
    frag = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (
        pathlib.Path(__file__).resolve().parent.parent
        / "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi")
    if not frag.is_file():
        print(f"FAIL: no such fragment: {frag}"); return 1
    code = re.sub(r"/\*.*?\*/", "", frag.read_text(), flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    fails = []
    for bad in SEQ_FORBIDDEN:
        # enable-ramp-delay contem ramp-delay como substring: nao confundir
        pat = r"(?<!enable-)" + re.escape(bad) if bad == "regulator-ramp-delay" else re.escape(bad)
        if re.search(pat, code):
            fails.append(f"sequencia nao-vendor presente: {bad}")
    rails = re.findall(r"(mt6363_\w+): [\w-]+ \{([^}]*)\};", code)
    if len(rails) != 36:
        fails.append(f"rails={len(rails)}, want 36")
    ramp = 0
    for lbl, body in rails:
        if "{" in body:
            fails.append(f"{lbl}: subno aninhado no rail")
        # Qualquer grafia DTS conta: duplicado sem espacos/hex nao
        # pode esconder-se atras do first-match de espacamento exacto.
        occ = len(re.findall(r"regulator-enable-ramp-delay\b", body))
        m = re.findall(r"regulator-enable-ramp-delay\s*=\s*"
                       r"<(0[xX][0-9a-fA-F]+|\d+)>\s*;", body)
        if lbl == "mt6363_isink_load":
            if occ: fails.append("isink_load com ramp inventado")
        elif occ != 1 or len(m) != 1 or int(m[0], 0) == 0:
            fails.append(f"{lbl}: enable-ramp-delay ausente/zero/duplicado "
                         f"occ={occ} {m}")
        else:
            ramp += 1
    print(f"rails={len(rails)}/36 ramp={ramp}/35 seq-forbidden-hit="
          f"{sum(1 for f in fails if 'sequencia' in f)}")
    for f in fails: print(f"FAIL: {f}")
    if fails: return 1
    print("verify OK: mt6363 seq = so enable-ramp-delay vendor (35 rails), "
          "sem enable/off-on/settling/soft-start/state-*")
    return 0
if __name__ == "__main__":
    sys.exit(main())
