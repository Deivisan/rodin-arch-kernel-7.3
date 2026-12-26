"""Regenera timer12_spec.json + fixtures negativas (deterministico)."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timer12_model as m  # noqa: E402


def _mut(spec, fn):
    s = copy.deepcopy(spec)
    fn(s)
    return s


def fixtures(spec):
    return {
        "fail-cntfrq-192mhz": _mut(spec, lambda s: s["cntfrq"].update(hz=19_200_000)),
        "fail-cntfrq-provado": _mut(spec, lambda s: s["cntfrq"].update(provado_hw=True)),
        "fail-authorizes-true": _mut(spec, lambda s: s.update(authorizes=True)),
        "fail-authorizes-string": _mut(spec, lambda s: s.update(authorizes="false")),
        "fail-hw-1": _mut(spec, lambda s: s.update(hw=1)),
        "fail-prova-hw-bool": _mut(spec, lambda s: s.update(prova_hw=False)),
        "fail-verdict-go": _mut(spec, lambda s: s.update(verdict="GO")),
        "fail-mult-off-by-one": _mut(
            spec, lambda s: s["clocksource"].update(mult=s["clocksource"]["mult"] + 1)),
        "fail-shift-23": _mut(spec, lambda s: s["clocksource"].update(shift=23)),
        "fail-rating-provado": _mut(
            spec, lambda s: s["clocksource"].update(rating_provado=True)),
        "fail-rating-negativo": _mut(
            spec, lambda s: s["clocksource"].update(rating_proposto=-1)),
        "fail-contador-provado": _mut(
            spec, lambda s: s["clocksource"].update(contador="cntvct-provado")),
        "fail-vdso-liberado": _mut(
            spec, lambda s: s["clocksource"].update(vdso="liberado")),
        "fail-min-delta-provado": _mut(
            spec, lambda s: s["clockevent"].update(min_delta_provado=True)),
        "fail-max-delta-32bits": _mut(
            spec, lambda s: s["clockevent"].update(max_delta_ticks=2**32 - 1)),
        "fail-ppi-provado": _mut(
            spec, lambda s: s["ppi_referencia"][1].update(provado_rodin=True)),
        "fail-ppi-virt-28": _mut(
            spec, lambda s: s["ppi_referencia"][1].update(ppi=28)),
        "fail-gate-fechado": _mut(
            spec, lambda s: s["gates"][0].update(status="fechado")),
        "fail-gate-fecha-offline": _mut(
            spec, lambda s: s["gates"][0].update(fecha_offline=True)),
        "fail-chave-extra": _mut(spec, lambda s: s.update(extra=1)),
        "fail-exemplo-adulterado": _mut(
            spec, lambda s: s["exemplos_cyc2ns"][1].update(ns_mult_shift=1000)),
        "fail-proibido-vazio": _mut(spec, lambda s: s.update(proibido=[])),
    }


def main():
    base = Path(__file__).resolve().parent
    spec = m.montar_spec()
    (base / "timer12_spec.json").write_text(
        json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    fx = base / "fixtures"
    fx.mkdir(exist_ok=True)
    for nome, dados in fixtures(spec).items():
        (fx / f"{nome}.json").write_text(
            json.dumps(dados, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    print(f"timer12: spec + {len(fixtures(spec))} fixtures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
