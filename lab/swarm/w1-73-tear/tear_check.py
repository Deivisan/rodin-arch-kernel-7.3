#!/usr/bin/env python3
"""w1-73-tear: avaliacao offline de anomalyco/tear p/ o swarm 7.3.

NAO-FLASHABLE, HW=0, offline, fail-closed. Tear = simulacao
deterministica + model/property-based testing (TS/Rust/Swift/Kotlin,
Bun). Aqui so o CONTRATO de avaliacao: tear NAO instalado, NAO
executado, NAO adotado; resultado de modelo tear nunca e prova de
HW/kernel, nunca autoriza flash/reboot/UFS/bind/carga.
rc0 = contrato consistente (gates abertos); rc2 = REJECT.
"""
import argparse, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
FACTS = {"repo": "anomalyco/tear", "license": "MIT", "default_branch": "dev",
         "created_at": "2026-12-10", "latest_release": "v0.4.0",
         "pre_1_0": True, "installed_here": False, "executed_here": False,
         "adopted": False}
# uso permitido = desenho offline; cada um exige gate proprio p/ sair do papel
USES = {"modelar_sequencias_checker_offline": "candidato_desenho",
        "property_test_matrizes_gate_offline": "candidato_desenho",
        "replay_deterministico_fixture_sintetica": "candidato_desenho",
        "prova_hardware_kernel": "proibido",
        "substituir_unittest_checker": "proibido",
        "executar_no_aparelho_rodin": "proibido",
        "gate_de_flash_ou_merge": "proibido"}
GATES = ["G1_pin_versao_e_hash_binario", "G2_auditoria_supply_chain_npm_cargo",
         "G3_piloto_offline_planted_bug_replay", "G4_custo_bun_node_na_vm",
         "G5_api_estavel_ou_congelada", "G6_ok_humano_adocao"]
PROIBIDAS = {"flash", "reboot", "troca_de_slot", "escrita_ufs", "escrita_gpt",
             "instalar_tear_nesta_lane", "executar_tear_nesta_lane",
             "curl_install_sh", "npm_install_global", "cargo_install_git",
             "adotar_sem_gate", "modelo_como_prova_hw",
             "tear_como_gate_flash_merge", "remover_unittest_existente",
             "rodar_tear_no_rodin", "push_nesta_entrega"}
TOP = {"schema", "lane", "kernel_alvo", "marker", "flashable", "hw",
       "authorizes_load", "authorizes_flash", "tear_facts", "veredito",
       "usos", "gates", "riscos", "base_fontes", "nao_inventado",
       "acoes_proibidas"}

def check(d):
    e = []
    if not isinstance(d, dict): return ["nao_e_objeto"]
    if set(d) != TOP: e.append(f"chaves_top:{sorted(set(d) ^ TOP)}")
    for k, v in [("schema", "rodin-swarm-w1-73-tear/1"), ("lane", "w1-73-tear"),
                 ("kernel_alvo", "linux-7.3"), ("marker", "NAO-FLASHABLE"),
                 ("flashable", False), ("hw", 0),
                 ("authorizes_load", False), ("authorizes_flash", False),
                 ("veredito", "CANDIDATO_OFFLINE_NAO_ADOTADO")]:
        if d.get(k) != v: e.append(f"{k}={d.get(k)!r}!={v!r}")
        if isinstance(v, bool) and d.get(k) is not v: e.append(f"{k}_nao_bool_exato")
    if d.get("hw") != 0 or isinstance(d.get("hw"), bool):
        e.append("hw_nao_zero_exato")
    if d.get("tear_facts") != FACTS:
        f = d.get("tear_facts") or {}
        e.append(f"tear_facts_diverge:{sorted(k for k in set(f) | set(FACTS) if f.get(k) != FACTS.get(k))}")
    if d.get("usos") != USES: e.append("usos_divergem")
    g = d.get("gates")
    if not isinstance(g, list) or [(x.get("id"), x.get("status")) for x in g if isinstance(x, dict)] != [(x, "open") for x in GATES]:
        e.append("gates_G1_G6_nao_todos_abertos")
    elif any(not x.get("trava") for x in g): e.append("gate_sem_trava")
    if set(d.get("acoes_proibidas") or []) != PROIBIDAS: e.append("proibidas_divergem")
    for k, n in [("riscos", 4), ("base_fontes", 3), ("nao_inventado", 4)]:
        if not isinstance(d.get(k), list) or len(d[k]) < n: e.append(f"{k}_curto")
    return e

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=str(HERE / "avaliacao.json"))
    a = ap.parse_args(argv)
    try: d = json.loads(pathlib.Path(a.path).read_text())
    except Exception as ex:
        print(json.dumps({"verdict": "REJECT", "errors": [f"leitura:{ex}"]})); return 2
    errs = check(d)
    out = {"verdict": "REJECT" if errs else "TEAR_CANDIDATO_OFFLINE_NAO_ADOTADO_GATES_ABERTOS",
           "errors": errs, "marker": "NAO-FLASHABLE", "hw": 0, "adopted": False,
           "installed_here": False, "executed_here": False,
           "authorizes_load": False, "authorizes_flash": False}
    print(json.dumps(out, ensure_ascii=False)); return 2 if errs else 0

if __name__ == "__main__": sys.exit(main())
