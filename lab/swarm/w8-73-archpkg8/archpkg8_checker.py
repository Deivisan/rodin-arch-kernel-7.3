#!/usr/bin/env python3
"""w8-73-archpkg8: ledger IgnorePkg/HoldPkg + deriva declarado/observado.

Eixo novo: governanca temporal do congelamento pacman (motivo, revisao,
expiracao, condicao de remocao, par kernel/headers) e deriva entre o
ledger desejado e um snapshot declarado/sintetico. Nao e desenho de
PKGBUILD (w1-archpkg), nao e receita/.SRCINFO (w1-pac), nao e plano de
transacao (w3-pac3). Offline, fail-closed, authorizes=false sempre:
nada e aplicado no aparelho (IgnorePkg segue pendente), nenhum pacman
vivo roda, kernel 7.3 NAO-FLASHABLE, HW=0.
"""
import json
import re
import sys
from datetime import date

SCHEMA = "w8-73-archpkg8/ignorepkg-ledger-v1"
PACOTES = {"linux-rodin", "linux-rodin-headers", "linux", "linux-headers",
           "linux-lts", "glibc", "pacman", "mkinitcpio", "kmod"}
KERNEL_PAR = ("linux-rodin", "linux-rodin-headers")
HOLD_EXATO = {"glibc", "pacman"}
MOTIVOS = {"kernel-73-nao-flashable", "hw-zero", "rollback-nao-provado",
           "assinatura-pendente", "protecao-remocao-acidental"}
CONDICOES = {"kernel-73-bootavel-provado", "ok-explicito-deivison",
             "revisao-manual-agendada", "nunca-sem-ok-explicito"}
SIGLEVELS = {"Required DatabaseOptional", "Required TrustedOnly"}
GATES = {"external_anchor", "real_pkgbuild_review",
         "hw_boot_one_block_rollback", "deivison_explicit_ok"}
# Tokens de comando/bypass em qualquer string: recusa dura (rc2).
PERIGOSOS = ("pacman -s", "-syu", "--noconfirm", "--nodeps", "--overwrite",
             "--force", "makepkg", "fastboot", "dd if=", "/dev/block",
             "sed -i", "tee /etc", "siglevel = never", "siglevel=never",
             "rm -rf", "mkinitcpio -p", "fastboot flash", "systemctl reboot")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VERSAO = re.compile(r"^\d+(\.\d+)+-\d+$")


def _tipo(v):
    return type(v).__name__


def _chaves(obj, esperado, onde, erros):
    if not isinstance(obj, dict):
        erros.append(f"{onde}: esperado objeto, veio {_tipo(obj)}")
        return False
    if set(obj) != esperado:
        erros.append(f"{onde}: chaves {sorted(obj)} != {sorted(esperado)}")
        return False
    return True


def _bool(obj, chave, esperado, onde, erros):
    v = obj.get(chave)
    if type(v) is not bool or v is not esperado:
        erros.append(f"{onde}.{chave}: esperado {esperado}, veio {v!r}")


def _data(v, onde, erros):
    if not isinstance(v, str) or not DATA.match(v):
        erros.append(f"{onde}: data ISO invalida {v!r}")
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        erros.append(f"{onde}: data inexistente {v!r}")
        return None


def _lista_canonica(v, onde, erros):
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        erros.append(f"{onde}: esperado lista de strings")
        return None
    if v != sorted(set(v)):
        erros.append(f"{onde}: lista nao canonica (ordenada/sem duplicado)")
        return None
    return v


def _scan_perigoso(obj, onde=""):
    achados = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            achados += _scan_perigoso(v, f"{onde}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            achados += _scan_perigoso(v, f"{onde}[{i}]")
    elif isinstance(obj, str):
        baixo = obj.lower()
        for tok in PERIGOSOS:
            if tok in baixo:
                achados.append(f"{onde}: token perigoso {tok!r}")
    return achados


def _scan_authorizes(obj, onde=""):
    achados = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if "authoriz" in k and v is not False:
                achados.append(f"{onde}.{k}: authorizes != false ({v!r})")
            achados += _scan_authorizes(v, f"{onde}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            achados += _scan_authorizes(v, f"{onde}[{i}]")
    return achados


def validar(doc):
    """Retorna (rc, erros, deriva). rc2=recusa dura, rc1=fail-closed."""
    if not isinstance(doc, dict):
        return 1, ["raiz: esperado objeto"], []
    perigosos = _scan_perigoso(doc)
    if perigosos:
        return 2, ["RECUSADO_NUNCA_EXECUTAR"] + perigosos, []
    erros = _scan_authorizes(doc)
    if not _chaves(doc, {"schema", "data_referencia", "intencao", "aparelho",
                         "ledger", "observado_declarado", "deriva_declarada",
                         "gates"}, "raiz", erros):
        return 1, erros, []
    if doc["schema"] != SCHEMA:
        erros.append(f"schema: {doc['schema']!r} != {SCHEMA!r}")
    ref = _data(doc["data_referencia"], "data_referencia", erros)

    inten = doc["intencao"]
    if _chaves(inten, {"executar", "authorizes", "authorizes_flash",
                       "nao_flashable", "operacao", "hw_percent",
                       "gate_real_closed", "aplica_no_aparelho"},
               "intencao", erros):
        _bool(inten, "executar", False, "intencao", erros)
        _bool(inten, "authorizes_flash", False, "intencao", erros)
        _bool(inten, "nao_flashable", True, "intencao", erros)
        _bool(inten, "gate_real_closed", True, "intencao", erros)
        _bool(inten, "aplica_no_aparelho", False, "intencao", erros)
        if inten["operacao"] != "auditar":
            erros.append("intencao.operacao: esperado 'auditar'")
        if type(inten["hw_percent"]) is not int or inten["hw_percent"] != 0:
            erros.append("intencao.hw_percent: esperado int 0 (bool nao vale)")

    ap = doc["aparelho"]
    kernel_exec = None
    if _chaves(ap, {"soc", "codename", "arch", "kernel_em_execucao",
                    "kernel_alvo", "ignorepkg_aplicado_no_aparelho",
                    "estado_ignorepkg"}, "aparelho", erros):
        if ap["soc"] != "MT6899" or ap["codename"] != "rodin":
            erros.append("aparelho: esperado MT6899/rodin")
        if ap["arch"] != "aarch64":
            erros.append("aparelho.arch: esperado aarch64 exato")
        if not isinstance(ap["kernel_em_execucao"], str) or \
                not re.match(r"^6\.6\.\d+$", ap["kernel_em_execucao"]):
            erros.append("aparelho.kernel_em_execucao: esperado 6.6.x provado")
        else:
            kernel_exec = ap["kernel_em_execucao"]
        if ap["kernel_alvo"] != "7.3":
            erros.append("aparelho.kernel_alvo: esperado '7.3'")
        # IgnorePkg pendente no aparelho: aplicar nao e desta lane.
        _bool(ap, "ignorepkg_aplicado_no_aparelho", False, "aparelho", erros)
        if ap["estado_ignorepkg"] != "pendente":
            erros.append("aparelho.estado_ignorepkg: esperado 'pendente'")

    # ---- ledger ------------------------------------------------------
    ledger = doc["ledger"]
    ignore, hold = {}, {}
    if not isinstance(ledger, list) or not 1 <= len(ledger) <= 8:
        erros.append("ledger: esperado lista de 1..8 entradas")
        ledger = ledger if isinstance(ledger, list) else []
    ordem = []
    for i, e in enumerate(ledger):
        onde = f"ledger[{i}]"
        if not _chaves(e, {"pacote", "tipo", "motivo_codigo", "escopo",
                           "versao_congelada", "revisao_em", "expira_em",
                           "condicao_remocao", "condicao_atendida", "dono",
                           "authorizes"}, onde, erros):
            continue
        ordem.append((str(e["tipo"]), str(e["pacote"])))
        pacote, tipo = e["pacote"], e["tipo"]
        if not isinstance(pacote, str) or pacote not in PACOTES:
            erros.append(f"{onde}.pacote: fora da allowlist {pacote!r}")
            continue
        if any(c in pacote for c in "*?[]"):
            erros.append(f"{onde}.pacote: glob proibido")
        if tipo not in ("IgnorePkg", "HoldPkg"):
            erros.append(f"{onde}.tipo: {tipo!r}")
            continue
        destino = ignore if tipo == "IgnorePkg" else hold
        if pacote in destino:
            erros.append(f"{onde}: duplicado {tipo} {pacote}")
        destino[pacote] = e
        if e["motivo_codigo"] not in MOTIVOS:
            erros.append(f"{onde}.motivo_codigo: fora da allowlist")
        if e["escopo"] != "exato":
            erros.append(f"{onde}.escopo: esperado 'exato' (sem glob/grupo)")
        if e["condicao_remocao"] not in CONDICOES:
            erros.append(f"{onde}.condicao_remocao: fora da allowlist")
        _bool(e, "condicao_atendida", False, onde, erros)
        if e["dono"] != "deivison":
            erros.append(f"{onde}.dono: esperado 'deivison'")
        vc = e["versao_congelada"]
        if pacote in KERNEL_PAR:
            if not isinstance(vc, str) or not VERSAO.match(vc) or \
                    (kernel_exec and not vc.startswith(kernel_exec + "-")):
                erros.append(f"{onde}.versao_congelada: esperado "
                             f"{kernel_exec}-<rel> (kernel em execucao)")
        elif vc is not None and not (isinstance(vc, str) and VERSAO.match(vc)):
            erros.append(f"{onde}.versao_congelada: null ou versao valida")
        rev = _data(e["revisao_em"], f"{onde}.revisao_em", erros)
        exp = _data(e["expira_em"], f"{onde}.expira_em", erros)
        if ref and rev and exp:
            if not ref <= rev <= date.fromordinal(ref.toordinal() + 90):
                erros.append(f"{onde}.revisao_em: fora de [ref, ref+90d]")
            if not rev < exp:
                erros.append(f"{onde}: expira_em deve ser > revisao_em")
            if exp.toordinal() - ref.toordinal() > 180:
                erros.append(f"{onde}.expira_em: congelamento > 180d "
                             "sem revisao (silencioso/permanente)")
    if ordem != sorted(ordem) or len(set(ordem)) != len(ordem):
        erros.append("ledger: nao canonico por (tipo, pacote)")

    # Par kernel/headers: congelar um sem o outro quebra o par.
    if bool(KERNEL_PAR[0] in ignore) != bool(KERNEL_PAR[1] in ignore):
        erros.append("ledger: linux-rodin e -headers devem congelar juntos")
    elif KERNEL_PAR[0] in ignore:
        a, b = ignore[KERNEL_PAR[0]], ignore[KERNEL_PAR[1]]
        for campo in ("revisao_em", "expira_em", "condicao_remocao",
                      "motivo_codigo"):
            if a[campo] != b[campo]:
                erros.append(f"ledger: par kernel/headers diverge em {campo}")
    if not ignore:
        erros.append("ledger: nenhum IgnorePkg declarado")
    if hold and set(hold) != HOLD_EXATO:
        erros.append(f"ledger: HoldPkg deve ser exatamente {sorted(HOLD_EXATO)}")

    # ---- observado declarado (snapshot sintetico, nao leitura viva) --
    obs = doc["observado_declarado"]
    obs_ignore, obs_hold = None, None
    if _chaves(obs, {"fonte", "observado_em", "pacman_conf_sha256",
                     "ignorepkg", "holdpkg", "siglevel"},
               "observado_declarado", erros):
        if obs["fonte"] != "sintetico-declarado":
            erros.append("observado.fonte: esperado 'sintetico-declarado' "
                         "(snapshot vivo nao e prova nesta lane)")
        oem = _data(obs["observado_em"], "observado.observado_em", erros)
        if ref and oem and not 0 <= (ref - oem).days <= 30:
            erros.append("observado.observado_em: idade fora de 0..30d")
        if not isinstance(obs["pacman_conf_sha256"], str) or \
                not SHA256.match(obs["pacman_conf_sha256"]):
            erros.append("observado.pacman_conf_sha256: 64 hex minusculo")
        obs_ignore = _lista_canonica(obs["ignorepkg"],
                                     "observado.ignorepkg", erros)
        obs_hold = _lista_canonica(obs["holdpkg"], "observado.holdpkg", erros)
        if obs["siglevel"] not in SIGLEVELS:
            erros.append("observado.siglevel: fora da allowlist (Never reprova)")

    # ---- deriva: desejado x observado --------------------------------
    deriva = sorted(set(ignore) - set(obs_ignore or []))
    if obs_ignore is not None:
        extras = sorted(set(obs_ignore) - set(ignore))
        if extras:
            erros.append(f"deriva: observado tem IgnorePkg nao declarado "
                         f"no ledger {extras}")
        if obs_ignore:
            erros.append("deriva: observado ja contem IgnorePkg, mas o "
                         "estado e pendente e nada foi aplicado/verificado "
                         "no aparelho (aplicacao parcial alegada reprova)")
    if obs_hold is not None and set(obs_hold) != set(hold):
        erros.append("deriva: HoldPkg observado diverge do ledger")
    der = doc["deriva_declarada"]
    if _chaves(der, {"pendentes", "estado", "authorizes"},
               "deriva_declarada", erros):
        pend = _lista_canonica(der["pendentes"], "deriva.pendentes", erros)
        if pend is not None and pend != deriva:
            erros.append(f"deriva.pendentes {pend} != calculada {deriva}")
        if der["estado"] != "pendente-aplicacao":
            erros.append("deriva.estado: esperado 'pendente-aplicacao'")

    gates = doc["gates"]
    if _chaves(gates, GATES, "gates", erros):
        for g in sorted(GATES):
            _bool(gates, g, False, "gates", erros)
    return (0 if not erros else 1), erros, deriva


def main(argv):
    if len(argv) != 2:
        print("uso: archpkg8_checker.py <manifesto.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 1
    rc, erros, deriva = validar(doc)
    if rc == 0:
        print(f"PASS deriva_pendentes={deriva} authorizes=false")
    else:
        for e in erros:
            print(f"FAIL {e}")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
