#!/usr/bin/env python3
"""port166-4: gate pre-voo slot/PSCI/Volume+ p/ teste 7.3 (licoes do 6.6.166).

Somente leitura, offline: parseia um bundle JSON ja capturado (dump
`fastboot getvar all`, /proc/cmdline, /proc/bootconfig, bootargs_ext e
recibo do gesto Volume+). NUNCA executa fastboot/adb, nunca escreve
particao/UFS/GPT, nunca troca slot, nunca reinicia. authorizes=false
sempre: PASS so diz "leitura sa e rollback comprovado"; flash/reboot/
set_active exigem OK explicito do Deivison nomeando a acao.

Tres licoes do .166 cruzadas num gate so (fail-closed, rc 3 = BLOCKED):
  #523 slot-retry-count:a zerou -> unbootable:a=yes -> fallback p/ _b.
       Exige retry(alvo)>=2, unbootable(alvo)=no, current-slot=alvo,
       coerencia retry/unbootable/successful, sem duplicata conflitante.
  #522 rodin.psci_reject_backoff=1 estava na imagem mas NAO em
       /proc/cmdline (bootargs_ext so log_buf_len=4M). String na imagem
       nao prova nada: exige o param exatamente 1x no cmdline vivo,
       slot_suffix exatamente 1 linha canonica "_a" no bootconfig e
       sem conflito cmdline x bootconfig. Param so na imagem = BLOCKED.
  #598 gesto Volume+ NAO comprovado (rescue modo 2 e boot normal full
       dual nao provam o gesto). Sem recibo completo do gesto na mesma
       coorte (full+dual), com OK do dono e retorno sem alterar o _b,
       o rollback por Volume+ NAO pode ser assumido = BLOCKED.
       Metodo proibido: `fastboot reboot recovery` (hardbrick rodin;
       certo e `fastboot reboot` + segurar Volume Up, com OK nomeado).
"""
import argparse
import json
import pathlib
import re
import sys

PARAM_PSCI = "rodin.psci_reject_backoff"
VALOR_PSCI = "1"
_TOKENS_ESCRITA = ("flash ", "erase", "set_active", "oem unlock", "wipe",
                   "fastboot reboot recovery")
_RE_GETVAR = re.compile(
    r"^(?:\(bootloader\)\s*)?([a-z0-9][a-z0-9\-]*(?::[a-z0-9_\-]+)?)"
    r"\s*[:=]\s*(\S+)\s*$")
_RE_SLOT_BC = re.compile(r'^androidboot\.slot_suffix = "(_[ab])"$')


def _parse_getvar(texto, viol):
    if not isinstance(texto, str) or not texto.strip():
        viol.append("getvar_ausente")
        return {}
    baixo = texto.lower()
    for tok in _TOKENS_ESCRITA:
        if tok in baixo:
            viol.append(f"token_escrita_no_dump:{tok.strip()}")
    if "failed" in baixo:
        viol.append("getvar_failed")
    variaveis = {}
    for bruta in texto.splitlines():
        linha = bruta.strip()
        if not linha or linha.startswith(("#", "Finished.", "OKAY")):
            continue
        m = _RE_GETVAR.match(linha)
        if not m:
            viol.append(f"getvar_linha_invalida:{linha[:60]}")
            continue
        chave, valor = m.group(1).lower(), m.group(2).lower()
        if chave in variaveis and variaveis[chave] != valor:
            viol.append(f"getvar_duplicata_conflitante:{chave}")
        variaveis.setdefault(chave, valor)
    return variaveis


def _check_slot(v, alvo, viol, alertas):
    outro = "b" if alvo == "a" else "a"
    for chave in ("current-slot", "slot-count",
                  f"slot-retry-count:{alvo}", f"slot-unbootable:{alvo}",
                  f"slot-successful:{alvo}", f"slot-retry-count:{outro}",
                  f"slot-unbootable:{outro}", f"slot-successful:{outro}"):
        if chave not in v:
            viol.append(f"var_critica_ausente:{chave}")
    if viol:
        return
    if v["slot-count"] != "2":
        viol.append(f"slot_count!=2:{v['slot-count']}")
    if v["current-slot"] != alvo:
        viol.append(f"current_slot!={alvo}:{v['current-slot']}"
                    " (fallback ja aconteceu?)")
    for slot in (alvo, outro):
        bruto = v[f"slot-retry-count:{slot}"]
        if not bruto.isdigit() or not 0 <= int(bruto) <= 7:
            viol.append(f"retry_fora_da_faixa:{slot}={bruto}")
            continue
        retry = int(bruto)
        unboot = v[f"slot-unbootable:{slot}"]
        succ = v[f"slot-successful:{slot}"]
        if unboot not in ("yes", "no") or succ not in ("yes", "no"):
            viol.append(f"vocabulario_invalido:{slot}")
        if (unboot == "yes") != (retry == 0):
            viol.append(f"incoerencia_retry_unbootable:{slot}"
                        f" retry={retry} unbootable={unboot}")
        if succ == "yes" and unboot == "yes":
            viol.append(f"successful_e_unbootable:{slot}")
        if slot == alvo:
            if retry <= 1:  # 0 = caso #523; 1 = proxima falha marca
                viol.append(f"retry_alvo<=1:{retry} (#523)")
            elif retry == 2:
                alertas.append("retry_alvo=2: margem curta")
            if unboot != "no":
                viol.append(f"unbootable_alvo!=no:{unboot} (#523)")
            if succ != "yes":
                alertas.append("alvo ainda nao successful: retry segue"
                               " decrementando a cada tentativa")
        elif unboot == "yes":
            alertas.append(f"outro slot ({outro}) unbootable: sem fallback")


def _check_psci(bundle, alvo, viol):
    cmdline = bundle.get("cmdline")
    if not isinstance(cmdline, str) or not cmdline.strip():
        viol.append("cmdline_ausente")
        return
    tokens = cmdline.split()
    psci = [t for t in tokens if t.startswith(PARAM_PSCI + "=")
            or t == PARAM_PSCI]
    if len(psci) != 1:
        onde = ("so_na_imagem/bootargs_ext" if bundle.get("param_na_imagem")
                else "ausente")
        viol.append(f"param_psci_no_cmdline_x{len(psci)}:{onde} (#522:"
                    " string na imagem nao prova param aplicado)")
    elif psci[0] != f"{PARAM_PSCI}={VALOR_PSCI}":
        viol.append(f"param_psci_valor_errado:{psci[0]}")
    # qualquer rodin.* duplicado conflitante = ambiguo
    vistos = {}
    for t in tokens:
        if t.startswith("rodin.") and "=" in t:
            k, val = t.split("=", 1)
            if k in vistos and vistos[k] != val:
                viol.append(f"rodin_param_conflitante:{k}")
            vistos[k] = val
    bootconfig = bundle.get("bootconfig")
    if not isinstance(bootconfig, str) or not bootconfig.strip():
        viol.append("bootconfig_ausente (duplicado conflitante some inteiro"
                    " no kernel: ausencia != segue)")
        return
    linhas = [ln.strip() for ln in bootconfig.splitlines()
              if "slot_suffix" in ln]
    canon = [m.group(1) for ln in linhas if (m := _RE_SLOT_BC.match(ln))]
    if len(linhas) != 1 or canon != [f"_{alvo}"]:
        viol.append(f"slot_suffix_bootconfig_invalido:{linhas}")
    for t in tokens:
        if t.startswith("androidboot.slot_suffix="):
            if t.split("=", 1)[1].strip('"') != f"_{alvo}":
                viol.append(f"slot_suffix_cmdline_conflita:{t}")


def _check_volume(bundle, viol):
    ev = bundle.get("volume_mais")
    if not isinstance(ev, dict):
        viol.append("volume_mais_sem_recibo (#598: gesto nao comprovado,"
                    " rollback nao pode ser assumido)")
        return
    exigido = {"gesto": "volume_plus", "comprovado": True,
               "ok_dono_explicito": True, "alterou_slot_b": False,
               "retorno_normal": True}
    for campo, esperado in exigido.items():
        if ev.get(campo) != esperado:
            viol.append(f"volume_mais_{campo}!={esperado}:{ev.get(campo)!r}"
                        " (#598)")
    for campo in ("modo", "tag_full", "tag_dual", "prontidao"):
        if not ev.get(campo):
            viol.append(f"volume_mais_sem_{campo} (#598: mesma coorte"
                        " full+dual)")
    metodo = str(ev.get("metodo", "")).lower()
    if "fastboot reboot recovery" in metodo:
        viol.append("metodo_proibido:fastboot reboot recovery (hardbrick)")
    if ev.get("tag_full") and ev.get("tag_full") == ev.get("tag_dual"):
        viol.append("volume_mais_tag_full==tag_dual (coorte incoerente)")


def auditar(bundle, alvo="a"):
    viol, alertas = [], []
    if not isinstance(bundle, dict):
        return {"veredito": "BLOCKED", "violacoes": ["bundle_nao_dict"],
                "alertas": [], "authorizes": False}
    if alvo not in ("a", "b"):
        viol.append(f"alvo_invalido:{alvo}")
        alvo = "a"
    _check_slot(_parse_getvar(bundle.get("getvar"), viol), alvo, viol, alertas)
    _check_psci(bundle, alvo, viol)
    _check_volume(bundle, viol)
    return {"veredito": "PASS_LEITURA" if not viol else "BLOCKED",
            "alvo": alvo, "violacoes": sorted(set(viol)),
            "alertas": alertas, "authorizes": False,
            "issues": [523, 522, 598], "hw": 0}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bundle", help="JSON capturado (getvar/cmdline/"
                    "bootconfig/bootargs_ext/volume_mais)")
    ap.add_argument("--alvo", default="a", choices=("a", "b"))
    args = ap.parse_args(argv)
    if not args.bundle:
        ap.error("--bundle obrigatorio (offline, somente leitura)")
    try:
        bundle = json.loads(pathlib.Path(args.bundle).read_text())
    except Exception as exc:  # fail-closed
        print(json.dumps({"veredito": "BLOCKED", "authorizes": False,
                          "violacoes": [f"bundle_ilegivel:{exc}"]}))
        return 3
    resultado = auditar(bundle, args.alvo)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0 if resultado["veredito"] == "PASS_LEITURA" else 3


if __name__ == "__main__":
    sys.exit(main())
