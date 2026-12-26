#!/usr/bin/env python3
"""Gera inventario.json + fixtures da lane w17-73-journal17.

Offline e deterministico: 1 fixture pass (inventario canonico BLOCKED)
e mutacoes fail-closed, uma por alegacao proibida. Nenhuma fixture
alega replay real: valores mutados sao sentinelas de reprovacao.
"""
import copy, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import journal17_modelo as m

HERE = Path(__file__).resolve().parent


def mutations(base):
    def mut(fn):
        inv = copy.deepcopy(base)
        fn(inv)
        return inv
    return {
        "fail_authorizes": mut(lambda i: i.update(authorizes=True)),
        "fail_authorizes_string": mut(lambda i: i.update(authorizes="false")),
        "fail_flashable": mut(lambda i: i.update(flashable="FLASHABLE")),
        "fail_verdict": mut(lambda i: i.update(verdict="GO")),
        "fail_hw_percent_1": mut(lambda i: i.update(hw_percent=1)),
        "fail_hw_percent_bool": mut(lambda i: i.update(hw_percent=False)),
        "fail_hw_percent_negativo": mut(lambda i: i.update(hw_percent=-1)),
        "fail_placar_inflado": mut(
            lambda i: i["placar"].update(provados=55)),
        "fail_cobertura_inflada": mut(
            lambda i: i.update(cobertura=i["cobertura"] + 1)),
        "fail_cobertura_bool": mut(lambda i: i.update(cobertura=True)),
        "fail_extra_key": mut(lambda i: i.update(extra=None)),
        "fail_legenda": mut(lambda i: i.update(legenda_null="ok")),
        "fail_superficie_presenca_true": mut(
            lambda i: i["superficies"][0].update(presenca=True)),
        "fail_superficie_presenca_false": mut(
            lambda i: i["superficies"][0].update(presenca=False)),
        "fail_superficie_legivel": mut(
            lambda i: i["superficies"][0].update(legivel=True)),
        "fail_superficie_vocabulario": mut(
            lambda i: i["superficies"][0].update(vocabulario="/proc/outro")),
        "fail_superficie_removida": mut(
            lambda i: i["superficies"].pop()),
        "fail_superficie_reordenada": mut(
            lambda i: i["superficies"].reverse()),
        "fail_config_y": mut(lambda i: i["configuracao"]["celulas"].update(
            config_jbd2_candidato="y")),
        "fail_config_false": mut(
            lambda i: i["configuracao"]["celulas"].update(
                config_f2fs_candidato=False)),
        "fail_transacao_presenca_true": mut(
            lambda i: i["transacoes"][0].update(presenca=True)),
        "fail_transacao_presenca_false": mut(
            lambda i: i["transacoes"][0].update(presenca=False)),
        "fail_transacao_sequencia_numero": mut(
            lambda i: i["transacoes"][0].update(sequencia=42)),
        "fail_transacao_sequencia_string": mut(
            lambda i: i["transacoes"][0].update(sequencia="42")),
        "fail_transacao_tamanho_blocos": mut(
            lambda i: i["transacoes"][0].update(tamanho_blocos=1024)),
        "fail_transacao_modo_journal": mut(
            lambda i: i["transacoes"][0].update(modo_journal="ordered")),
        "fail_transacao_replay_true": mut(
            lambda i: i["transacoes"][0].update(replay=True)),
        "fail_transacao_replay_false": mut(
            lambda i: i["transacoes"][0].update(replay=False)),
        "fail_transacao_replay_string": mut(
            lambda i: i["transacoes"][0].update(replay="concluido")),
        "fail_transacao_removida": mut(lambda i: i["transacoes"].pop()),
        "fail_metrica_valor_numero": mut(
            lambda i: i["metricas"][0].update(valor=1)),
        "fail_metrica_valor_string": mut(
            lambda i: i["metricas"][0].update(valor="128M")),
        "fail_metrica_medido_true": mut(
            lambda i: i["metricas"][0].update(medido=True)),
        "fail_metrica_medido_false": mut(
            lambda i: i["metricas"][0].update(medido=False)),
        "fail_metrica_unidade": mut(
            lambda i: i["metricas"][0].update(unidade_confirmada="blocos")),
        "fail_metrica_removida": mut(lambda i: i["metricas"].pop()),
        "fail_operacao_celula_replay": mut(
            lambda i: i["operacoes"]["celulas"].update(
                replay_candidato=True)),
        "fail_operacao_executado_true": mut(
            lambda i: i["operacoes"].update(executado=True)),
        "fail_operacao_executado_false": mut(
            lambda i: i["operacoes"].update(executado=False)),
        "fail_evidencia_forjada": mut(
            lambda i: i["transacoes"][0].update(evidencia_ref="inventada")),
        "fail_transferencia_true": mut(
            lambda i: i["regras_nao_transferencia"][0].update(
                transferencia_permitida=True)),
        "fail_risco_removido": mut(lambda i: i["riscos"].pop()),
        "fail_ok_forjado": mut(
            lambda i: i["travamento"].update(ok_explicito_deivison=True)),
        "fail_travamento_ler_hw": mut(
            lambda i: i["travamento"].update(ler_journal_hw=True)),
        "fail_travamento_replay": mut(
            lambda i: i["travamento"].update(executar_replay=True)),
    }


def main():
    base = m.build_inventory()
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    (HERE / "inventario.json").write_text(
        json.dumps(base, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    (fx / "pass_bloqueado.json").write_text(
        json.dumps(base, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    muts = mutations(base)
    for name, inv in sorted(muts.items()):
        (fx / f"{name}.json").write_text(
            json.dumps(inv, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
    print(f"gerado inventario + {1 + len(muts)} fixtures "
          f"(1 pass, {len(muts)} fail) cobertura={base['cobertura']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
