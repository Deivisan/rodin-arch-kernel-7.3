"""Checker fail-closed do desenho timer12. PASS = coerente e ainda NO_GO."""
import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timer12_model as m  # noqa: E402

TOP = {"schema", "lane", "verdict", "nao_flashable", "authorizes",
       "authorizes_flash", "authorizes_hw_write", "prova_hw", "hw",
       "cntfrq", "clocksource", "clockevent", "ppi_referencia",
       "exemplos_cyc2ns", "gates", "proibido"}


def _keys(obj, esperado, onde, erros):
    if type(obj) is not dict:
        erros.append(f"{onde}: nao e dict")
        return False
    if set(obj) != esperado:
        erros.append(f"{onde}: chaves {sorted(set(obj) ^ esperado)}")
        return False
    return True


def _int(obj, campo, onde, erros, minimo=None):
    v = obj.get(campo)
    if not m.eh_int(v):
        erros.append(f"{onde}.{campo}: nao e int estrito ({v!r})")
        return None
    if minimo is not None and v < minimo:
        erros.append(f"{onde}.{campo}: {v} < {minimo}")
    return v


def _false(obj, campo, onde, erros):
    if obj.get(campo) is not False:
        erros.append(f"{onde}.{campo}: deve ser false booleano")


def validar(spec):
    erros = []
    if not _keys(spec, TOP, "spec", erros):
        return erros
    if spec["schema"] != "w12-73-timer12/v1":
        erros.append("schema divergente")
    if spec["lane"] != "w12-73-timer12":
        erros.append("lane divergente")
    if spec["verdict"] != "NO_GO_CLOCKSOURCE_REGISTER":
        erros.append("verdict nao e NO_GO")
    if spec["nao_flashable"] is not True:
        erros.append("nao_flashable deve ser true booleano")
    for campo in ("authorizes", "authorizes_flash", "authorizes_hw_write"):
        _false(spec, campo, "spec", erros)
    for campo in ("prova_hw", "hw"):
        if _int(spec, campo, "spec", erros, 0) not in (0, None):
            erros.append(f"spec.{campo}: deve ser 0 (HW=0)")

    c = spec["cntfrq"]
    if _keys(c, {"hz", "fonte", "provado_hw", "divergencia", "tick_ns_num",
                 "tick_ns_den", "ticks_por_us", "ticks_por_ms",
                 "ticks_por_s"}, "cntfrq", erros):
        # 13 MHz e a referencia: outro valor reprova, sem reescala silenciosa.
        if _int(c, "hz", "cntfrq", erros, 1) != m.CNTFRQ_REF_HZ:
            erros.append("cntfrq.hz != 13000000 (referencia)")
        if c["fonte"] != "referencia-brief":
            erros.append("cntfrq.fonte deve declarar referencia, nao medicao")
        _false(c, "provado_hw", "cntfrq", erros)
        if c["divergencia"] != "fail-closed-sem-registro":
            erros.append("divergencia de CNTFRQ deve ser fail-closed")
        if Fraction(_int(c, "tick_ns_num", "cntfrq", erros, 1) or 1,
                    _int(c, "tick_ns_den", "cntfrq", erros, 1) or 1) \
                != Fraction(10**9, m.CNTFRQ_REF_HZ):
            erros.append("tick ns racional divergente")
        for campo, esperado in (("ticks_por_us", 13), ("ticks_por_ms", 13_000),
                                ("ticks_por_s", m.CNTFRQ_REF_HZ)):
            if _int(c, campo, "cntfrq", erros, 1) != esperado:
                erros.append(f"cntfrq.{campo} != {esperado}")

    cs = spec["clocksource"]
    if _keys(cs, {"nome_proposto", "rating_proposto", "rating_provado",
                  "mask_bits", "mult", "shift", "mult_regra", "shift_regra",
                  "alvo_maxsec", "erro_ppb_num", "erro_ppb_den",
                  "max_delta_cycles", "max_delta_s_piso", "contador",
                  "vdso", "watchdog"}, "clocksource", erros):
        if cs["nome_proposto"] != "arch_sys_counter":
            erros.append("nome_proposto divergente")
        if _int(cs, "rating_proposto", "clocksource", erros, 1) \
                != m.RATING_PROPOSTO:
            erros.append("rating_proposto divergente da proposta")
        _false(cs, "rating_provado", "clocksource", erros)
        if _int(cs, "mask_bits", "clocksource", erros, 1) != m.MASK_BITS:
            erros.append("mask_bits != 64")
        if _int(cs, "alvo_maxsec", "clocksource", erros, 1) != m.ALVO_MAXSEC:
            erros.append("alvo_maxsec divergente")
        shift = _int(cs, "shift", "clocksource", erros, 0)
        mult = _int(cs, "mult", "clocksource", erros, 1)
        if shift is not None and shift != m.escolher_shift():
            erros.append("shift nao e o maior que satisfaz a regra de desenho")
        if mult is not None and shift is not None:
            if mult >= 2**32:
                erros.append("mult nao cabe em 32 bits")
            if mult != m.mult_para_shift(m.CNTFRQ_REF_HZ, shift):
                erros.append("mult nao recomputa round(1e9*2^shift/hz)")
            err = m.erro_ppb(m.CNTFRQ_REF_HZ, mult, shift)
            num = _int(cs, "erro_ppb_num", "clocksource", erros)
            den = _int(cs, "erro_ppb_den", "clocksource", erros, 1)
            if None not in (num, den) and Fraction(num, den) != err:
                erros.append("erro_ppb nao recomputa")
            if abs(err) >= 1:
                erros.append("|erro| >= 1 ppb: desenho fora do orcamento")
            if err >= 0:
                erros.append("erro deveria ser negativo (vies visivel, nao exato)")
            mdc = m.max_delta_cycles(mult)
            if _int(cs, "max_delta_cycles", "clocksource", erros, 1) != mdc:
                erros.append("max_delta_cycles nao recomputa")
            if _int(cs, "max_delta_s_piso", "clocksource", erros, 1) \
                    != mdc // m.CNTFRQ_REF_HZ:
                erros.append("max_delta_s_piso nao recomputa")
            if mdc < m.ALVO_MAXSEC * m.CNTFRQ_REF_HZ:
                erros.append("max_delta abaixo do alvo de 3600 s")
        if cs["mult_regra"] != "round(1e9*2^shift/hz)":
            erros.append("mult_regra divergente")
        if cs["shift_regra"] != "maior-shift-mult32-maxdelta>=alvo":
            erros.append("shift_regra divergente")
        # Contador/VDSO/watchdog sao decisoes pendentes, nunca "provado".
        if cs["contador"] != "cntvct-vs-cntpct-pendente-7.3":
            erros.append("contador deve seguir pendente")
        if cs["vdso"] != "pendente-acesso-el0":
            erros.append("vdso deve seguir pendente")
        if cs["watchdog"] != "pendente":
            erros.append("watchdog deve seguir pendente")

    ev = spec["clockevent"]
    if _keys(ev, {"modo_proposto", "comparador", "tval_bits",
                  "min_delta_ticks_proposto", "min_delta_ns",
                  "min_delta_provado", "max_delta_ticks",
                  "max_delta_ns_piso", "max_delta_s_piso"},
             "clockevent", erros):
        if ev["modo_proposto"] != "oneshot":
            erros.append("clockevent deve ser oneshot no desenho")
        if ev["comparador"] != "cval-64bits":
            erros.append("comparador deve ser cval-64bits")
        if _int(ev, "tval_bits", "clockevent", erros, 1) != m.TVAL_BITS:
            erros.append("tval_bits != 32")
        if _int(ev, "min_delta_ticks_proposto", "clockevent", erros, 1) \
                != m.MIN_DELTA_TICKS_PROPOSTO:
            erros.append("min_delta_ticks_proposto divergente")
        if _int(ev, "min_delta_ns", "clockevent", erros, 1) \
                != m.MIN_DELTA_TICKS_PROPOSTO * 1000 // 13:
            erros.append("min_delta_ns nao recomputa")
        _false(ev, "min_delta_provado", "clockevent", erros)
        teto = m.max_delta_clockevent_ticks()
        if _int(ev, "max_delta_ticks", "clockevent", erros, 1) != teto:
            erros.append("max_delta_ticks != 2^31-1 (teto TVAL assinado)")
        if _int(ev, "max_delta_ns_piso", "clockevent", erros, 1) \
                != m.cyc2ns_exato_piso(teto):
            erros.append("max_delta_ns_piso nao recomputa")
        if _int(ev, "max_delta_s_piso", "clockevent", erros, 1) \
                != teto // m.CNTFRQ_REF_HZ:
            erros.append("max_delta_s_piso nao recomputa")

    ppi = spec["ppi_referencia"]
    if type(ppi) is not list or len(ppi) != len(m.PPI_REFERENCIA):
        erros.append("ppi_referencia: tamanho divergente")
    else:
        for item, (nome, num) in zip(ppi, m.PPI_REFERENCIA):
            if not _keys(item, {"nome", "ppi", "provado_rodin"}, "ppi", erros):
                continue
            if item["nome"] != nome or _int(item, "ppi", "ppi", erros, 0) != num:
                erros.append(f"ppi {nome} divergente da referencia generica")
            _false(item, "provado_rodin", "ppi", erros)

    if spec["exemplos_cyc2ns"] != m.exemplos_cyc2ns():
        erros.append("exemplos_cyc2ns nao recomputam")

    gates = spec["gates"]
    if type(gates) is not list or [g.get("id") for g in gates
                                   if type(g) is dict] != list(m.GATES) \
            or len(gates) != len(m.GATES):
        erros.append("gates: conjunto/ordem divergente")
    else:
        for g in gates:
            if not _keys(g, {"id", "status", "fecha_offline"}, "gate", erros):
                continue
            if g["status"] != "pendente":
                erros.append(f"gate {g['id']}: status nao e pendente")
            _false(g, "fecha_offline", "gate", erros)

    if spec["proibido"] != list(m.PROIBIDO):
        erros.append("proibido divergente")
    return erros


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", default=None)
    args = ap.parse_args(argv)
    base = Path(__file__).resolve().parent
    caminho = Path(args.fixture) if args.fixture else base / "timer12_spec.json"
    try:
        spec = json.loads(caminho.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed: ilegivel reprova
        print(f"FAIL timer12: {exc}")
        return 1
    erros = validar(spec)
    if erros:
        for e in erros:
            print(f"FAIL timer12: {e}")
        return 1
    print("PASS timer12 NO_GO_CLOCKSOURCE_REGISTER NAO-FLASHABLE HW=0 "
          "authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
