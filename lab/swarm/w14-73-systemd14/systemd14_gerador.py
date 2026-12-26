#!/usr/bin/env python3
"""Gera inventario.json + fixtures (1 PASS BLOCKED + negativas por eixo)."""
import copy, json
from pathlib import Path
import systemd14_model as m

HERE = Path(__file__).resolve().parent

def dump(name, inv):
    (HERE / name).write_text(
        json.dumps(inv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def main():
    base = m.build_inventory()
    dump("inventario.json", base)
    dump("fixtures/pass_bloqueado.json", base)
    def mut(name, fn):
        inv = copy.deepcopy(base); fn(inv); dump(f"fixtures/{name}.json", inv)
    mut("fail_authorizes_true", lambda i: i.update(authorizes=True))
    mut("fail_authorizes_string", lambda i: i.update(authorizes="false"))
    mut("fail_hw_1", lambda i: i.update(hw_percent=1))
    mut("fail_hw_bool", lambda i: i.update(hw_percent=False))
    mut("fail_flashable", lambda i: i.update(flashable="FLASHABLE"))
    mut("fail_verdict_pass", lambda i: i.update(verdict="PASS"))
    mut("fail_placar_inflado", lambda i: i["placar"].update(provados=55))
    mut("fail_cobertura_inflada", lambda i: i.update(cobertura=i["cobertura"] + 1))
    mut("fail_cobertura_bool", lambda i: i.update(cobertura=True))
    mut("fail_extra_key", lambda i: i.update(extra="x"))
    mut("fail_legenda", lambda i: i.update(legenda_null="provado"))
    mut("fail_unit_enable_true", lambda i: i["units_desenho"][0].update(enable=True))
    mut("fail_unit_enable_false", lambda i: i["units_desenho"][0].update(enable=False))
    mut("fail_unit_instalado", lambda i: i["units_desenho"][1].update(instalado=True))
    mut("fail_unit_exec_start", lambda i: i["units_desenho"][0].update(exec_start="setpriv"))
    mut("fail_unit_wanted_by", lambda i: i["units_desenho"][2].update(wanted_by="multi-user.target"))
    mut("fail_unit_removida", lambda i: i["units_desenho"].pop())
    mut("fail_unit_estado_pass", lambda i: i["units_desenho"][0].update(estado="PASS"))
    mut("fail_target_alcancado", lambda i: i["targets_desenho"][5].update(alcancado=True))
    mut("fail_target_ordem_numero", lambda i: i["targets_desenho"][0].update(ordem_desenho=1))
    mut("fail_profile_comando", lambda i: i["rodin_profile_setpriv"]["celulas"].update(comando_setpriv_exato="setpriv --clear-groups"))
    mut("fail_profile_usuario_numero", lambda i: i["rodin_profile_setpriv"]["celulas"].update(usuario_alvo=1000))
    mut("fail_profile_transferencia", lambda i: i["rodin_profile_setpriv"].update(transferencia_6_6_para_7_3_permitida=True))
    mut("fail_enable_symlink", lambda i: i["enable_instalacao"]["alegacoes"].update(symlink_wants=True))
    mut("fail_enable_preset_false", lambda i: i["enable_instalacao"]["alegacoes"].update(preset_aplicado=False))
    mut("fail_boot_alegado", lambda i: i["boot"].update(boot=True))
    mut("fail_boot_pid1", lambda i: i["boot"]["celulas"].update(pid1="systemd"))
    mut("fail_hardening_preenchido", lambda i: i["hardening_desenho"]["celulas"].update(protect_system="strict"))
    mut("fail_regra_transferencia", lambda i: i["regras_nao_transferencia"][3].update(transferencia_permitida=True))
    mut("fail_ok_forjado", lambda i: i["travamento"].update(bloco_unico="systemd"))
    mut("fail_flip_true", lambda i: i["travamento"].update(flip_permitido=True))
    mut("fail_habilitar_units", lambda i: i["travamento"].update(habilitar_units=True))
    print("gerado inventario + fixtures")

if __name__ == "__main__":
    main()
