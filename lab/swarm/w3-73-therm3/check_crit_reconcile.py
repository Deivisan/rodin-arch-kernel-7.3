#!/usr/bin/env python3
"""w3-73-therm3 v2: reconciliacao crit offline 7.3 x vivo 6.6, fail-closed.

NAO-FLASHABLE, prova HW=0, `authorizes_flip` sempre False. Endurece a
v1 (PR #112 follow-up): la, bool passava por int (canal True == 1),
status "enabled"/"OKAY" contava como inativo, a contagem do vivo podia
ser reescrita (57 registradas + 0 ausentes fechava), zona duplicada era
sobrescrita em silencio, chave desconhecida/proibida era ignorada,
crit adotado baixo/negativo passava, e gate textual completo
autorizava flip. Aqui: envelope v2 exato, tipos estritos, vivo fixado
no medido, multi-erro sem fail-fast, e NENHUM manifesto autoriza
flip/ativo/cooling-map nesta lane -- gate completo so significa
"pronto para revisao do dono", porque evidencia em JSON nao e prova
verificavel por esta lane (HW=0).

Retratos confrontados (ja no repo, nenhuma medicao nova):
  offline 7.3: LVTS disabled, 2 zonas cpu/gpu canais 0/1 placeholder,
               crit 125000 mC placeholder, histerese 2000, maps=0,
               polling 1000/250 dormente
  vivo 6.6   : 57 zonas, 17 registradas (29 LVTS + 11 vtskin
               ausentes), crit 119000 mC, histerese 2000, maps=0,
               polling 0/0
Delta crit = +6000 mC: o placeholder dispararia 6 C tarde demais.

Uso: check_crit_reconcile.py manifesto.json [--json]
Exit: 0 = PASS estrutural (nunca autoriza flip), 1 = FAIL, 2 = entrada
ilegivel (JSON invalido, chave duplicada, NaN/Infinity, >256 KiB).
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

SCHEMA = "w3-73-therm3/v2"
CRIT_VIVO_MC = 119000
CRIT_PLACEHOLDER_MC = 125000
CRIT_MIN_MC, CRIT_MAX_MC = 40000, 150000
HISTERESE_MAX_MC = 10000
MAX_BYTES = 256 * 1024
PROVAS_GATE = (
    "canal_lvts_verificado",
    "critico_conferido_vivo",
    "cooling_registrado",
    "polling_medido",
    "ok_explicito_dono",
)
CANAIS_ESPERADOS = {"cpu-thermal": 0, "gpu-thermal": 1}
# Vivo medido, fixado: manifesto nao reescreve o retrato vivo.
VIVO_ESPERADO = {
    "zonas_total": 57, "zonas_registradas": 17, "ausentes_lvts": 29,
    "ausentes_vtskin": 11, "crit_mc": CRIT_VIVO_MC, "cooling_maps": 0,
    "polling_delay_ms": 0, "passive_delay_ms": 0,
}
CHAVES_TOPO = {"schema", "kernel", "device", "soc", "flashable",
               "authorizes_flip", "synthetic", "mode",
               "offline", "vivo", "decisao", "gate"}
CHAVES_OFFLINE = {"lvts_status", "zonas", "cooling_maps",
                  "polling_delay_ms", "passive_delay_ms"}
CHAVES_ZONA = {"nome", "canal", "status", "crit_mc",
               "crit_histerese_mc", "crit_origem"}
CHAVES_DECISAO = {"flip", "crit_adotado_mc"}
CHAVES_PROVA = {"ok", "evidencia"}
ORIGENS_CRIT = {"placeholder", "vivo_conferido", "desenho_sintetico"}
STATUS_VALIDOS = {"disabled", "okay"}
MODES = {"atual", "desenho_sintetico"}
CHAVES_PROIBIDAS = {"serial", "token", "password", "senha", "command",
                    "comando", "content_base64", "flash", "reboot",
                    "write_trip", "set_cur_state", "set_governor",
                    "enable_zone", "authorizes", "ufs_write"}
# Evidencia com qualquer marcador nao conta como prova real.
MARCADORES_SINTETICOS = (
    "sintetic", "placeholder", "fixture", "mock", "desenho",
    "inventad", "simulad", "exemplo", "tbd", "todo", "xxx",
    "sem hardware", "hw0", "nao medido", "nao verificado",
    "chute", "estimativa",
)
_METACHAR = re.compile(r"(\.\.|;|\$\(|`|&&|\|\||\n|\r)")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _norm(s):
    return unicodedata.normalize("NFKD", s.lower()).encode(
        "ascii", "ignore").decode()


def _prova_ok(gate, nome):
    """Prova vale so com ok=true estrito + evidencia referenciavel.

    Evidencia precisa citar artefato (digito, '/' ou '#'), ter >=16
    caracteres e nao conter marcador sintetico nem metacaractere.
    Isto nao certifica verdade -- so barra gate de fachada.
    """
    p = gate.get(nome) if isinstance(gate, dict) else None
    if not isinstance(p, dict) or p.get("ok") is not True:
        return False
    ev = p.get("evidencia")
    if not isinstance(ev, str) or len(ev.strip()) < 16:
        return False
    if _METACHAR.search(ev):
        return False
    if not any(c.isdigit() or c in "/#" for c in ev):
        return False
    baixo = _norm(ev)
    return not any(m in baixo for m in MARCADORES_SINTETICOS)


def verificar(m):
    erros, avisos, flip_blockers = [], [], ["hw0_lane_never_authorizes_flip"]

    def erro(cod):
        if cod not in erros:
            erros.append(cod)

    def aviso(cod):
        if cod not in avisos:
            avisos.append(cod)

    def fblock(cod):
        if cod not in flip_blockers:
            flip_blockers.append(cod)

    def resultado(delta=None, gate_ok=False):
        return {"ok": not erros, "structural_ok": not erros,
                "erros": erros, "avisos": avisos,
                "flip_blockers": flip_blockers,
                "delta_crit_mc": delta, "gate_completo": gate_ok,
                "flashable": False, "authorizes_flip": False}

    if not isinstance(m, dict):
        erro("MANIFESTO_INVALIDO: nao e objeto")
        return resultado()

    # --- chaves proibidas em qualquer nivel + envelope exato --------
    def scan(obj, caminho=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(k, str) and k.lower() in CHAVES_PROIBIDAS:
                    erro(f"CHAVE_PROIBIDA: {caminho}{k}")
                scan(v, f"{caminho}{k}.")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                scan(v, f"{caminho}[{i}].")
    scan(m)

    def chaves_exatas(obj, esperadas, onde):
        if not isinstance(obj, dict):
            erro(f"CAMPO_AUSENTE: '{onde}' ausente/nao-objeto")
            return False
        for k in sorted(set(obj) - esperadas):
            erro(f"CHAVE_DESCONHECIDA: {onde}.{k}")
        for k in sorted(esperadas - set(obj)):
            erro(f"CAMPO_AUSENTE: {onde}.{k}")
        return True

    chaves_exatas(m, CHAVES_TOPO, "topo")
    if m.get("schema") != SCHEMA:
        erro(f"SCHEMA_INVALIDO: esperado {SCHEMA!r} (v1 sem envelope "
             "nao e aceito em silencio)")
    for campo, esperado in (("kernel", "7.3"), ("device", "rodin"),
                            ("soc", "mt6899")):
        if m.get(campo) != esperado:
            erro(f"IDENTIDADE_INVALIDA: {campo}={m.get(campo)!r} "
                 f"!= {esperado!r}")
    for campo in ("flashable", "authorizes_flip"):
        if m.get(campo) is not False:
            erro(f"ALEGACAO_PROIBIDA: {campo} tem de ser false bool "
                 f"estrito, veio {m.get(campo)!r}")
    synthetic = m.get("synthetic")
    if not isinstance(synthetic, bool):
        erro(f"SYNTHETIC_INVALIDO: {synthetic!r} nao e bool")
        synthetic = False
    mode = m.get("mode")
    if mode not in MODES:
        erro(f"MODE_INVALIDO: {mode!r}")
    elif (mode == "desenho_sintetico") is not synthetic:
        erro("MODE_SYNTHETIC_DIVERGENTE: desenho_sintetico exige "
             "synthetic=true e atual exige synthetic=false")
    if synthetic:
        fblock("desenho_sintetico_nao_e_retrato_do_rodin")

    off, vivo = m.get("offline"), m.get("vivo")
    dec, gate = m.get("decisao"), m.get("gate")
    ok_off = chaves_exatas(off, CHAVES_OFFLINE, "offline")
    ok_vivo = chaves_exatas(vivo, set(VIVO_ESPERADO), "vivo")
    ok_dec = chaves_exatas(dec, CHAVES_DECISAO, "decisao")
    ok_gate = chaves_exatas(gate, set(PROVAS_GATE), "gate")
    if not ok_off:
        off = {}
    if not ok_vivo:
        vivo = {}
    if not ok_dec:
        dec = {}
    if not ok_gate:
        gate = {}

    # --- gate: forma estrita antes de contar prova ------------------
    for nome in PROVAS_GATE:
        p = gate.get(nome)
        if not isinstance(p, dict):
            if nome in gate:
                erro(f"PROVA_INVALIDA: gate.{nome} nao e objeto")
            continue
        chaves_exatas(p, CHAVES_PROVA, f"gate.{nome}")
        if not isinstance(p.get("ok"), bool):
            erro(f"PROVA_OK_INVALIDO: gate.{nome}.ok={p.get('ok')!r} "
                 "nao e bool estrito")
        ev = p.get("evidencia")
        if not isinstance(ev, str):
            erro(f"EVIDENCIA_INVALIDA: gate.{nome}.evidencia nao e str")
        elif p.get("ok") is False and ev.strip():
            erro(f"EVIDENCIA_SEM_OK: gate.{nome} ok=false com "
                 "evidencia preenchida e ambiguo")
        elif p.get("ok") is True and synthetic:
            erro(f"GATE_EM_SINTETICO: gate.{nome} ok=true em desenho "
                 "sintetico nunca conta")
    faltam = [p for p in PROVAS_GATE if not _prova_ok(gate, p)]
    gate_ok = not faltam and not synthetic
    for nome in faltam:
        fblock(f"gate_sem_prova:{nome}")

    # --- vivo fixado no medido (contagem fecha E valores exatos) ----
    for campo, esperado in VIVO_ESPERADO.items():
        v = vivo.get(campo)
        if not _is_int(v):
            erro(f"VIVO_INVALIDO: vivo.{campo}={v!r} nao e int estrito")
        elif v != esperado:
            erro(f"VIVO_DIVERGENTE: vivo.{campo}={v} != medido "
                 f"{esperado} (manifesto nao reescreve o vivo)")
    if all(_is_int(vivo.get(c)) for c in
           ("zonas_total", "zonas_registradas",
            "ausentes_lvts", "ausentes_vtskin")):
        soma = (vivo["zonas_registradas"] + vivo["ausentes_lvts"]
                + vivo["ausentes_vtskin"])
        if soma != vivo["zonas_total"]:
            erro(f"CONTAGEM_VIVO: {vivo['zonas_registradas']}+"
                 f"{vivo['ausentes_lvts']}+{vivo['ausentes_vtskin']} "
                 f"!= {vivo['zonas_total']}")

    # --- offline: LVTS, zonas, polling, cooling ---------------------
    lvts_status = off.get("lvts_status")
    if lvts_status not in STATUS_VALIDOS:
        erro(f"LVTS_STATUS_INVALIDO: {lvts_status!r} (so disabled/okay; "
             "ausente nao e implicito aceito)")
    ativos = []
    if lvts_status == "okay":
        ativos.append("lvts")
    elif lvts_status == "disabled":
        fblock("lvts_disabled")

    zonas = off.get("zonas")
    if not isinstance(zonas, list):
        erro("ZONAS_INVALIDAS: offline.zonas nao e lista")
        zonas = []
    if len(zonas) != len(CANAIS_ESPERADOS):
        erro(f"ZONAS_QUANTIDADE: {len(zonas)} != 2 (cpu/gpu skeleton)")
    por_nome, crits_off, histereses = {}, [], []
    for i, z in enumerate(zonas):
        if not isinstance(z, dict):
            erro(f"ZONA_INVALIDA: zonas[{i}] nao e objeto")
            continue
        chaves_exatas(z, CHAVES_ZONA, f"zonas[{i}]")
        nome = z.get("nome")
        if nome not in CANAIS_ESPERADOS:
            erro(f"ZONA_DESCONHECIDA: {nome!r}")
            continue
        if nome in por_nome:
            erro(f"ZONA_DUPLICADA: {nome} (duplicada nao sobrescreve)")
            continue
        por_nome[nome] = z
        canal = z.get("canal")
        if not _is_int(canal) or canal != CANAIS_ESPERADOS[nome]:
            erro(f"CANAL_DIVERGENTE: {nome} canal={canal!r} != "
                 f"{CANAIS_ESPERADOS[nome]} int estrito (nao verificado)")
        status = z.get("status")
        if status not in STATUS_VALIDOS:
            erro(f"ZONA_STATUS_INVALIDO: {nome} status={status!r} "
                 "(enabled/OKAY/ausente nao contam como disabled)")
        elif status == "okay":
            ativos.append(nome)
        else:
            fblock(f"zona_disabled:{nome}")
        crit, hist, origem = (z.get("crit_mc"),
                              z.get("crit_histerese_mc"),
                              z.get("crit_origem"))
        if not _is_int(crit) or not CRIT_MIN_MC <= crit <= CRIT_MAX_MC:
            erro(f"CRIT_OFFLINE_INVALIDO: {nome} crit_mc={crit!r} fora "
                 f"de [{CRIT_MIN_MC},{CRIT_MAX_MC}] int estrito")
        else:
            crits_off.append(crit)
        if not _is_int(hist) or not 0 <= hist <= HISTERESE_MAX_MC:
            erro(f"HISTERESE_INVALIDA: {nome} {hist!r} fora de "
                 f"[0,{HISTERESE_MAX_MC}] int estrito")
        else:
            histereses.append(hist)
            if _is_int(crit) and crit - hist < CRIT_MIN_MC:
                erro(f"HISTERESE_EXCESSIVA: {nome} crit-histerese "
                     f"{crit - hist} < {CRIT_MIN_MC}")
        if origem not in ORIGENS_CRIT:
            erro(f"CRIT_ORIGEM_INVALIDA: {nome} {origem!r}")
        elif origem == "placeholder" and crit != CRIT_PLACEHOLDER_MC:
            erro(f"PLACEHOLDER_DIVERGENTE: {nome} origem placeholder "
                 f"com crit={crit!r} != {CRIT_PLACEHOLDER_MC}")
        elif crit == CRIT_PLACEHOLDER_MC and origem != "placeholder":
            erro(f"PLACEHOLDER_MASCARADO: {nome} crit "
                 f"{CRIT_PLACEHOLDER_MC} com origem {origem!r}")
        elif origem == "vivo_conferido" and crit != CRIT_VIVO_MC:
            erro(f"VIVO_CONFERIDO_DIVERGENTE: {nome} crit={crit!r} "
                 f"!= vivo {CRIT_VIVO_MC}")
        elif origem == "desenho_sintetico" and not synthetic:
            erro(f"DESENHO_EM_ATUAL: {nome} origem desenho_sintetico "
                 "em manifesto atual")
    for nome in CANAIS_ESPERADOS:
        if nome not in por_nome:
            erro(f"ZONA_AUSENTE: offline sem {nome}")
    if len(set(histereses)) > 1:
        aviso(f"HISTERESE_DIVERGENTE_ENTRE_ZONAS: {sorted(histereses)}")

    polling, passive = off.get("polling_delay_ms"), off.get("passive_delay_ms")
    for campo, v in (("polling_delay_ms", polling),
                     ("passive_delay_ms", passive)):
        if not _is_int(v) or v < 0:
            erro(f"POLLING_INVALIDO: offline.{campo}={v!r} "
                 "nao e int >= 0 estrito")
    if _is_int(polling) and _is_int(passive):
        if polling and passive > polling:
            erro(f"POLLING_PASSIVO_MAIOR: passive {passive} > "
                 f"polling {polling}")
        if ativos and polling == 0:
            erro("POLLING_ZERO_ATIVO: zona/LVTS okay com polling 0")
        if not ativos and polling:
            aviso(f"POLLING_DORMENTE: offline {polling}/{passive} ms "
                  "declarado em zona disabled, vivo 0/0; custo/IRQ "
                  "nao medidos")
            fblock("polling_nao_medido")

    maps = off.get("cooling_maps")
    if not _is_int(maps) or maps < 0:
        erro(f"COOLING_MAPS_INVALIDO: {maps!r} nao e int >= 0 estrito")
        maps = None
    if maps == 0 and vivo.get("cooling_maps") == 0:
        aviso("COOLING_MAPS_ZERO_AMBOS: offline e vivo sem cooling-map; "
              "nenhuma protecao passiva a vender")
        fblock("cooling_maps_zero")
    elif maps:
        if not _prova_ok(gate, "cooling_registrado"):
            erro("COOLER_SEM_PROVA: cooling-maps offline > 0 sem prova "
                 "cooling_registrado (cpu/charger/backlight ausentes "
                 "no vivo)")
        erro("COOLING_MAP_NAO_AUTORIZADO_NESTA_LANE: HW=0 nao "
             "verifica cooler; mapa exige lane com hardware")

    # --- decisao: flip/ativo nunca autorizado aqui ------------------
    flip = dec.get("flip")
    if not isinstance(flip, bool):
        erro(f"FLIP_INVALIDO: decisao.flip={flip!r} nao e bool estrito")
        flip = False
    if ativos:
        if not gate_ok:
            erro(f"FLIP_SEM_GATE: ativos {sorted(ativos)} sem 5 provas "
                 f"com evidencia real (faltam: {', '.join(faltam)})")
        erro(f"ATIVO_NAO_AUTORIZADO_NESTA_LANE: {sorted(ativos)} okay "
             "exige hardware + OK do dono fora desta lane")
    if flip:
        if not gate_ok:
            erro("FLIP_SEM_GATE: decisao.flip=true sem gate completo "
                 f"(faltam: {', '.join(faltam)})")
        erro("FLIP_NAO_AUTORIZADO_NESTA_LANE: gate textual completo "
             "so habilita revisao do dono, nunca flip (HW=0)")

    # --- crit adotado ------------------------------------------------
    adotado = dec.get("crit_adotado_mc")
    delta = (max(crits_off) - CRIT_VIVO_MC) if crits_off else None
    if CRIT_PLACEHOLDER_MC in crits_off and not ativos:
        aviso(f"CRIT_PLACEHOLDER_DORMENTE: offline "
              f"{CRIT_PLACEHOLDER_MC} mC = vivo +{delta} mC "
              f"(+{delta // 1000} C), disabled, nao adotado")
        fblock("crit_placeholder_125000")
    if crits_off and min(crits_off) < CRIT_VIVO_MC and not ativos:
        aviso(f"CRIT_OFFLINE_ABAIXO_VIVO: {min(crits_off)} < "
              f"{CRIT_VIVO_MC} mC dormente (dispararia cedo demais)")
    if adotado is not None:
        if not _is_int(adotado) or not CRIT_MIN_MC <= adotado <= CRIT_MAX_MC:
            erro(f"CRIT_ADOTADO_INVALIDO: {adotado!r} fora de "
                 f"[{CRIT_MIN_MC},{CRIT_MAX_MC}] int estrito/null")
        else:
            if adotado == CRIT_PLACEHOLDER_MC:
                erro("CRIT_PLACEHOLDER_ADOTADO: 125000 mC e placeholder "
                     "nao verificado; vivo = 119000 mC")
            if adotado > CRIT_VIVO_MC and not _prova_ok(
                    gate, "critico_conferido_vivo"):
                erro(f"CRIT_ACIMA_VIVO: adotado {adotado} > vivo "
                     f"{CRIT_VIVO_MC} mC sem prova critico_conferido_vivo")
            if not _prova_ok(gate, "critico_conferido_vivo"):
                erro("CRIT_ADOTADO_SEM_PROVA: adotar qualquer crit "
                     "(mesmo == vivo) exige critico_conferido_vivo")
            if crits_off and adotado not in crits_off:
                erro(f"CRIT_ADOTADO_DIVERGE_OFFLINE: adotado {adotado} "
                     f"nao esta nos crit offline {sorted(set(crits_off))}")
            erro("CRIT_ADOCAO_NAO_AUTORIZADA_NESTA_LANE: adocao e "
                 "decisao com hardware, fora desta lane HW=0")

    if not flip and not ativos and adotado is None and not erros:
        aviso("RECONCILIADO_SEM_FLIP: manter LVTS/zonas disabled ate "
              "as 5 provas existirem com evidencia verificavel")
    return resultado(delta=delta, gate_ok=gate_ok)


check = verificar  # alias no padrao das lanes w1/w36


def _sem_duplicadas(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"chave JSON duplicada: {k!r}")
        obj[k] = v
    return obj


def _constante_invalida(nome):
    raise ValueError(f"constante JSON proibida: {nome}")


def carregar(path):
    dados = Path(path).read_bytes()
    if len(dados) > MAX_BYTES:
        raise ValueError(f"manifesto > {MAX_BYTES} bytes")
    return json.loads(dados.decode("utf-8"),
                      object_pairs_hook=_sem_duplicadas,
                      parse_constant=_constante_invalida)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("manifesto", help="JSON de reconciliacao v2")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        m = carregar(args.manifesto)
    except (OSError, ValueError) as e:  # JSONDecodeError/Unicode: ValueError
        print(f"erro de entrada: {e}", file=sys.stderr)
        return 2
    r = verificar(m)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"delta_crit_mc={r['delta_crit_mc']} "
              f"gate_completo={r['gate_completo']} "
              "authorizes_flip=false")
        for e in r["erros"]:
            print(f"ERRO  {e}")
        for w in r["avisos"]:
            print(f"AVISO {w}")
        print("PASS estrutural (NAO-FLASHABLE)" if r["ok"]
              else "FAIL (fail-closed)")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
