"""Matriz do eixo quota17: cada eixo variado isoladamente + combinacoes.

Esperado: somente a linha canonica (presenca null, limite null,
claimed false, HW=0, flashable/authorizes false) passa. Qualquer
alegacao de presenca/limite/unidade/fonte, ou afrouxamento de trava,
falha fechado. Nenhum limite numerico e alegado nesta lane.
"""
import copy

from quota17_model import canonical

# (eixo, caminho, valores_nao_canonicos)
AXES = [
    ("presence", ("quota", "presence"), [0, 1, True, "present", [], {}]),
    ("limit", ("quota", "limit"), [0, 1, 100, -1, 1.5, True, "unlimited", "none"]),
    ("claimed", ("quota", "claimed"), [True, 0, 1, "false", None]),
    ("unit", ("quota", "unit"), ["bytes", "requests", 0, True]),
    ("source", ("quota", "source"), ["datasheet", "hw-probe", 0, True]),
    ("flashable", ("flashable",), [True, 0, "false", None]),
    ("hw", ("hw",), [1, -1, True, False, "0", 0.0, None]),
    ("authorizes", ("authorizes",), [True, 0, "false", None]),
    ("kernel", ("kernel",), ["6.6", "7.3.0", 7.3, None]),
    ("lane", ("lane",), ["w17-73-quota16", "", None]),
    ("design", ("design",), ["presence-known", "limit-claimed", None]),
]


def _set(record, path, value):
    node = record
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = copy.deepcopy(value)


def build_matrix():
    rows = [{"id": "canonical", "record": canonical(), "expected_pass": True}]
    for axis, path, values in AXES:
        for i, value in enumerate(values):
            rec = canonical()
            _set(rec, path, value)
            rows.append({
                "id": "%s-%d" % (axis, i),
                "axis": axis,
                "record": rec,
                "expected_pass": False,
            })
    # Estruturais: chave extra / faltante / quota nao-objeto / vazio.
    rec = canonical(); rec["extra"] = None
    rows.append({"id": "extra-top-key", "record": rec, "expected_pass": False})
    rec = canonical(); rec["quota"]["usage"] = None
    rows.append({"id": "extra-quota-key", "record": rec, "expected_pass": False})
    rec = canonical(); del rec["quota"]["presence"]
    rows.append({"id": "missing-presence", "record": rec, "expected_pass": False})
    rec = canonical(); del rec["authorizes"]
    rows.append({"id": "missing-authorizes", "record": rec, "expected_pass": False})
    for i, bad in enumerate([None, [], "quota", 0, True]):
        rec = canonical(); rec["quota"] = bad
        rows.append({"id": "quota-not-object-%d" % i, "record": rec,
                     "expected_pass": False})
    rows.append({"id": "empty", "record": {}, "expected_pass": False})
    rows.append({"id": "null-record", "record": None, "expected_pass": False})
    # Combinacao alegando limite completo (presenca+limite+fonte): falha.
    rec = canonical()
    rec["quota"].update(presence=1, limit=100, claimed=True,
                        unit="requests", source="datasheet")
    rows.append({"id": "full-claim", "record": rec, "expected_pass": False})
    return rows


MATRIX = build_matrix()
