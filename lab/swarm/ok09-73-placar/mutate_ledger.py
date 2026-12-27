#!/usr/bin/env python3
"""Mutacoes do ledger ok09: TODAS devem ser BLOCKED (fail-closed).

Negativos da lane (antes nao havia nenhum): schema/kernel/device/soc
trocados, campo extra com authorizes/credito, bool/float como int,
ids de subsistema/gate trocados, fonte sha nao-hex/duplicada/traversal,
not_cells inflado, texto unlock/nota reivindicando flash/HW, tipo
nao-objeto. Uso: python3 mutate_ledger.py (rc=0 se todas recusadas).
NAO-FLASHABLE HW=0: nao autoriza flash/probe/write.
"""
import copy
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_ledger as chk  # noqa: E402

BASE = json.loads((HERE / "ledger.json").read_text(encoding="utf-8"))


def mutations():
    """(nome, ledger_mutado) -- cada um viola exatamente uma regra."""
    out = []

    def mut(name, fn):
        d = copy.deepcopy(BASE)
        fn(d)
        out.append((name, d))

    mut("kernel_6.6", lambda d: d.update(kernel="6.6"))
    mut("device_soc_outros", lambda d: d.update(device="outro", soc="MT0000"))
    mut("schema_lixo", lambda d: d.update(schema="qualquer/v99"))
    mut("schema_removido", lambda d: d.pop("schema"))
    mut("campo_extra_authorizes", lambda d: d.update(authorizes=True, hw_proven=190))
    mut("score_campo_extra", lambda d: d["score"].update(credited_cells=190))
    mut("one_cell_pp_errado", lambda d: d["score"].update(one_cell_pp_2dp=99.99))
    mut("deltas_bool", lambda d: d.update(deltas_recorded=False))
    mut("deltas_float", lambda d: d.update(deltas_recorded=0.0))
    mut("subsistema_ids_fake",
        lambda d: [s.update(id=f"fake-{i}") for i, s in enumerate(d["subsystems"])])
    mut("subsistema_campo_extra", lambda d: d["subsystems"][0].update(authorizes=True))
    mut("subsistema_hw_bool", lambda d: d["subsystems"][0].update(credited_hw_cells=False))
    mut("gates_ids_fake", lambda d: [g.update(id=f"X{i}") for i, g in enumerate(d["gates"])])
    mut("gate_campo_extra", lambda d: d["gates"][5].update(authorizes_flash=True))
    mut("fontes_sha_nao_hex", lambda d: [s.update(sha256="z" * 64) for s in d["sources"]])
    mut("fontes_ref_duplicada", lambda d: [s.update(ref="README.md") for s in d["sources"]])
    mut("fontes_ref_traversal", lambda d: d["sources"][0].update(ref="a/../../etc/passwd"))
    mut("not_cells_inflado", lambda d: d["not_cells"].update(docs_swarm_md=99999))
    mut("unlock_flash", lambda d: d.update(unlock_delta_honesto=["flash autorizado HW provado"]))
    mut("decomp_total_bool", lambda d: d["decomposition"]["hw"].update(total=False))
    mut("decomp_nota_flash",
        lambda d: d["decomposition"]["denominator"].update(note="HW provado, flash ok"))
    out += [("ledger_lista", []), ("ledger_string", "x"),
            ("score_lista", {**copy.deepcopy(BASE), "score": []}),
            ("subs_string", {**copy.deepcopy(BASE), "subsystems": "x"})]
    return out


def run():
    if chk.check(copy.deepcopy(BASE)):
        print("mutacoes: BASE recusada (inesperado)")
        return 1
    bad = [name for name, d in mutations() if not chk.check(d)]
    print(f"mutacoes: {len(mutations())} recusadas={len(mutations()) - len(bad)} "
          f"aceitas_indevidas={bad} NAO-FLASHABLE HW=0")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(run())
