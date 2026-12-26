"""Gera fixtures pass/fail do placar5 a partir do manifest (mutacoes)."""
import copy, json, pathlib
HERE = pathlib.Path(__file__).parent
base = json.loads((HERE / "manifest.json").read_text())

def mut(fn):
    m = copy.deepcopy(base); fn(m); return m

FIXTURES = {
    "pass-manifest": base,
    "fail-vazio": {},
    "fail-percent-inflado-2843": mut(lambda m: m["score"].update(percent_2dp=28.43)),
    "fail-percent-teto-29": mut(lambda m: m["claims"][2].update(text="29%", value=29)),
    "fail-percent-285": mut(lambda m: m["claims"][0].update(text="28,5%", value=28.5, decimals=1)),
    "fail-percent-string": mut(lambda m: m["score"].update(percent_2dp="28.42")),
    "fail-authorizes-string": mut(lambda m: m.update(authorizes="false")),
    "fail-authorizes-true": mut(lambda m: m.update(authorizes=True)),
    "fail-flashable-true": mut(lambda m: m.update(flashable=True)),
    "fail-hw-inventado": mut(lambda m: m["score"].update(hw_cells=1)),
    "fail-hw-percent": mut(lambda m: m["claims"][8].update(text="0,53%", value=0.53)),
    "fail-numerador-bool": mut(lambda m: m["score"].update(offline_cells=True)),
    "fail-numerador-55-sem-prova": mut(lambda m: m["score"].update(offline_cells=55)),
    "fail-denominador-reduzido": mut(lambda m: m["score"].update(denominator=95)),
    "fail-fracao-celulas-reduzida": mut(lambda m: m["claims"][3].update(text="27/95")),
    "fail-fracao-reduzida-errada": mut(lambda m: m["claims"][4].update(text="28/95")),
    "fail-pp-como-percent": mut(lambda m: m["claims"][5].update(text="+0,53%")),
    "fail-relativo-como-pp": mut(lambda m: m["claims"][6].update(text="+1,85pp", value=0.53)),
    "fail-delta-menor-que-celula": mut(lambda m: m["claims"][5].update(text="+0,01pp", value=0.01)),
    "fail-complemento-errado": mut(lambda m: m["claims"][7].update(text="71,57%", value=71.57)),
    "fail-canonico-1dp": mut(lambda m: m["claims"][0].update(text="28,4%", value=28.4, decimals=1)),
    "fail-decimals-negativo": mut(lambda m: m["claims"][0].update(decimals=-1)),
    "fail-claim-duplicada": mut(lambda m: m["claims"].append(dict(m["claims"][0]))),
    "fail-claim-desconhecida": mut(lambda m: m["claims"][0].update(kind="percent_aprox")),
    "fail-marco-75-exato": mut(lambda m: m["milestones"][2].update(reachable_exact=True)),
    "fail-marco-75-142": mut(lambda m: m["milestones"][2].update(cells_needed_total=142, extra_cells=88, percent_at_cells_2dp=74.74)),
    "fail-marco-extra-errado": mut(lambda m: m["milestones"][0].update(extra_cells=2)),
    "fail-kernel-66": mut(lambda m: m.update(kernel="6.6")),
    "fail-sem-travas": mut(lambda m: m.update(locks=[])),
    "fail-chave-desconhecida": mut(lambda m: m.update(extra=1)),
    "fail-next-errado": mut(lambda m: m["score"].update(next_percent_2dp=28.94)),
}

if __name__ == "__main__":
    out = HERE / "fixtures"; out.mkdir(exist_ok=True)
    for name, data in FIXTURES.items():
        (out / f"{name}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(FIXTURES)} fixtures ({sum(n.startswith('fail-') for n in FIXTURES)} fail)")
