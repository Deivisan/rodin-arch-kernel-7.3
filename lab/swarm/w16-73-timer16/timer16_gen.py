"""Regenera timer16_spec.json + fixtures negativas (deterministico)."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timer16_model as m  # noqa: E402


def _mut(spec, fn):
    s = copy.deepcopy(spec)
    fn(s)
    return s


def fixtures(spec):
    return {
        "fail-presenca-true": _mut(
            spec, lambda s: s["matriz"][0].update(presenca=True)),
        "fail-presenca-false": _mut(
            spec, lambda s: s["matriz"][0].update(presenca=False)),
        "fail-presenca-zero": _mut(
            spec, lambda s: s["matriz"][0].update(presenca=0)),
        "fail-presenca-string": _mut(
            spec, lambda s: s["matriz"][0].update(presenca="presente")),
        "fail-provado-true": _mut(
            spec, lambda s: s["matriz"][1].update(provado=True)),
        "fail-latencia-alegada": _mut(
            spec, lambda s: s["latencia"].update(alegada=True)),
        "fail-latencia-valor": _mut(
            spec, lambda s: s["latencia"].update(valor=1)),
        "fail-latencia-valor-string": _mut(
            spec, lambda s: s["latencia"].update(valor="baixa")),
        "fail-latencia-fonte": _mut(
            spec, lambda s: s["latencia"].update(fonte="estimativa")),
        "fail-authorizes-true": _mut(spec, lambda s: s.update(authorizes=True)),
        "fail-authorizes-string": _mut(
            spec, lambda s: s.update(authorizes="false")),
        "fail-hw-1": _mut(spec, lambda s: s.update(hw=1)),
        "fail-prova-hw-bool": _mut(spec, lambda s: s.update(prova_hw=False)),
        "fail-verdict-go": _mut(spec, lambda s: s.update(verdict="GO")),
        "fail-nao-flashable-false": _mut(
            spec, lambda s: s.update(nao_flashable=False)),
        "fail-linha-timer12-cntfrq": _mut(
            spec, lambda s: s["matriz"][0].update(id="cntfrq-clocksource")),
        "fail-fora-escopo-vazio": _mut(
            spec, lambda s: s.update(fora_de_escopo=[])),
        "fail-cobertura-adulterada": _mut(
            spec, lambda s: s["cobertura_categorias"].update(hrtimer=99)),
        "fail-ordem-invertida": _mut(
            spec, lambda s: s.update(
                ordem_topologica=list(reversed(s["ordem_topologica"])))),
        "fail-prontidao-pronto": _mut(
            spec, lambda s: s["prontidao"].update(prontos_para_uso=1)),
        "fail-dependencia-orfa": _mut(
            spec, lambda s: s["matriz"][1].update(depende_de=["nao-existe"])),
        "fail-categoria-desconhecida": _mut(
            spec, lambda s: s["matriz"][0].update(categoria="outra")),
        "fail-fonte-desconhecida": _mut(
            spec, lambda s: s["matriz"][0].update(fonte_esperada="chute")),
        "fail-gate-fechado": _mut(
            spec, lambda s: s["gates"][0].update(status="fechado")),
        "fail-gate-fecha-offline": _mut(
            spec, lambda s: s["gates"][0].update(fecha_offline=True)),
        "fail-chave-extra": _mut(spec, lambda s: s.update(extra=1)),
        "fail-matriz-vazia": _mut(spec, lambda s: s.update(matriz=[])),
        "fail-proibido-vazio": _mut(spec, lambda s: s.update(proibido=[])),
    }


def main():
    base = Path(__file__).resolve().parent
    spec = m.montar_spec()
    (base / "timer16_spec.json").write_text(
        json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    fx = base / "fixtures"
    fx.mkdir(exist_ok=True)
    todas = fixtures(spec)
    for nome, dados in todas.items():
        (fx / f"{nome}.json").write_text(
            json.dumps(dados, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    print(f"timer16: spec + {len(todas)} fixtures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
