#!/usr/bin/env python3
"""Checker fail-closed w1-73-defconfig (7.3 rodin/MT6899, NAO-FLASHABLE).

Offline, HW0: valida um plano JSON de fragmento defconfig proposto contra a
allowlist em matriz.json, e tambem o texto canonico do fragmento
(avaliar_fragmento). Nao roda olddefconfig, nao compila, nao toca HW.
Teto = pedir revisao; executar/authorizes/flashable sao sempre False.
Exit: 0 teto, 1 bloqueado, 2 erro de leitura/uso.
"""
import json
import re
import sys
from pathlib import Path

LANE = Path(__file__).resolve().parent
MATRIZ = json.loads((LANE / "matriz.json").read_text())
SIMBOLOS = {s["simbolo"]: s for s in MATRIZ["simbolos"]}
PROIBIDOS_SIMBOLO = {p["simbolo"]: p["motivo"] for p in MATRIZ["proibidos"]}
PROIBIDOS_ACAO = set(MATRIZ["proibidos_sempre"])

CHAVES_PLANO = {"lane", "kernel", "device", "soc", "nao_flashable",
                "flashable", "executar", "authorizes", "acoes_agora",
                "proibidos", "simbolos"}
CHAVES_SIMBOLO = {"simbolo", "valor", "categoria", "justificativa",
                  "evidencia"}
TOKENS_EXECUCAO = ("fastboot", "dd if=", "mkfs", "/dev/block", "flash ",
                   "reboot", "insmod", "modprobe", "tinymix", "aplay",
                   "olddefconfig &&", "make -j", "scp ", "ssh ")
RE_SIMBOLO = re.compile(r"^CONFIG_[A-Z0-9_]+$")
RE_LINHA = re.compile(r"^(CONFIG_[A-Z0-9_]+)=(y|m|n|[0-9]+|\"[^\"]*\")$")
RE_NOT_SET = re.compile(r"^# (CONFIG_[A-Z0-9_]+) is not set$")


def _resultado(bloqueadores):
    return {
        "veredito": ("FRAGMENTO_PROPOSTO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
                     if not bloqueadores else "BLOQUEADO_DEFCONFIG_7_3"),
        "bloqueadores": sorted(set(bloqueadores)),
        "nao_flashable": True,
        "flashable": False,
        "executar": False,
        "authorizes": False,
        "flash_reboot_ufs_autorizado": False,
    }


def _valor_ok(tipo, valor):
    if not isinstance(valor, str) or not valor or valor != valor.strip():
        return False
    if tipo == "bool":
        return valor in ("y", "n")
    if tipo == "tristate":
        return valor in ("y", "m", "n")
    if tipo == "int":
        return valor.isdigit() and not (len(valor) > 1 and valor[0] == "0")
    if tipo == "string":
        return len(valor) >= 2 and valor[0] == '"' and valor[-1] == '"' \
            and '"' not in valor[1:-1]
    return False


def avaliar(plano):
    b = []
    if not isinstance(plano, dict):
        return _resultado(["plano_nao_objeto"])
    if set(plano) != CHAVES_PLANO:
        b.append("chaves_plano_divergem:%s" % ",".join(
            sorted(set(plano) ^ CHAVES_PLANO)))
    for campo, esperado in (("lane", "w1-73-defconfig"), ("kernel", "7.3"),
                            ("device", "rodin"), ("soc", "MT6899")):
        if plano.get(campo) != esperado:
            b.append("identidade_diverge:%s" % campo)
    # Flags estritas: 0/1/"false"/None bloqueiam (bool e' subclasse de int).
    if plano.get("nao_flashable") is not True:
        b.append("nao_flashable_nao_true_estrito")
    for flag in ("flashable", "executar", "authorizes"):
        if plano.get(flag) is not False:
            b.append("flag_nao_false_estrito:%s" % flag)
    if plano.get("acoes_agora") != []:
        b.append("acoes_agora_nao_vazio")
    proibidos = plano.get("proibidos")
    if not isinstance(proibidos, list) or \
            not all(isinstance(x, str) for x in proibidos):
        b.append("proibidos_invalido")
    else:
        if len(proibidos) != len(set(proibidos)):
            b.append("proibidos_duplicado")
        for falta in sorted(PROIBIDOS_ACAO - set(proibidos)):
            b.append("proibido_ausente:%s" % falta)

    simbolos = plano.get("simbolos")
    if not isinstance(simbolos, list) or not simbolos:
        b.append("simbolos_invalido_ou_vazio")
        simbolos = []
    vistos = []
    for item in simbolos:
        if not isinstance(item, dict) or set(item) != CHAVES_SIMBOLO:
            b.append("chaves_simbolo_divergem")
            continue
        nome = item["simbolo"]
        if not isinstance(nome, str) or not RE_SIMBOLO.match(nome):
            b.append("simbolo_malformado:%r" % (nome,))
            continue
        vistos.append(nome)
        if nome in PROIBIDOS_SIMBOLO and item["valor"] != "n":
            b.append("simbolo_proibido:%s" % nome)
            continue
        spec = SIMBOLOS.get(nome)
        if spec is None:
            b.append("simbolo_fora_allowlist:%s" % nome)
            continue
        if item["categoria"] != spec["categoria"]:
            b.append("categoria_diverge_matriz:%s" % nome)
        if not _valor_ok(spec["tipo"], item["valor"]):
            b.append("valor_invalido_para_tipo:%s=%r" % (nome, item["valor"]))
        elif item["valor"] != spec["valor_esperado"]:
            # Inclui boot_critico rebaixado p/ =m e NR_CPUS divergente:
            # mudar valor exige revisar a matriz, nao so o plano.
            b.append("valor_diverge_matriz:%s=%s_esperado_%s"
                     % (nome, item["valor"], spec["valor_esperado"]))
        if spec["boot_critico"] and item["valor"] == "m":
            b.append("boot_critico_como_modulo:%s" % nome)
        for campo in ("justificativa", "evidencia"):
            v = item[campo]
            if not isinstance(v, str) or not v.strip():
                b.append("%s_vazia:%s" % (campo, nome))
            elif any(t in v.lower() for t in TOKENS_EXECUCAO):
                b.append("token_execucao:%s:%s" % (nome, campo))
    if len(vistos) != len(set(vistos)):
        b.append("simbolo_duplicado")
    if vistos != sorted(vistos):
        b.append("simbolos_fora_ordem_alfabetica")
    for falta in sorted(set(SIMBOLOS) - set(vistos)):
        b.append("simbolo_obrigatorio_ausente:%s" % falta)
    return _resultado(b)


def avaliar_fragmento(texto):
    """Texto canonico: header NAO-FLASHABLE + linhas ordenadas, sem CRLF."""
    b = []
    if not isinstance(texto, str) or not texto.strip():
        return _resultado(["fragmento_vazio_ou_nao_texto"])
    if "\r" in texto:
        b.append("fragmento_crlf")
    if not texto.endswith("\n"):
        b.append("fragmento_sem_newline_final")
    linhas = texto.split("\n")[:-1] if texto.endswith("\n") else texto.split("\n")
    if not linhas or "NAO-FLASHABLE" not in linhas[0] or \
            not linhas[0].startswith("#"):
        b.append("header_nao_flashable_ausente")
    vistos, valores = [], {}
    for linha in linhas[1:]:
        if linha != linha.strip() or "\t" in linha:
            b.append("linha_com_espaco_ou_tab:%r" % linha)
            continue
        m = RE_LINHA.match(linha)
        ns = RE_NOT_SET.match(linha)
        if m:
            nome, valor = m.group(1), m.group(2)
        elif ns:
            nome, valor = ns.group(1), "n"
        elif linha.startswith("#"):
            continue  # comentario comum apos o header
        else:
            b.append("linha_malformada:%r" % linha)
            continue
        vistos.append(nome)
        valores[nome] = valor
        if nome in PROIBIDOS_SIMBOLO and valor != "n":
            b.append("simbolo_proibido:%s" % nome)
        elif nome not in SIMBOLOS:
            b.append("simbolo_fora_allowlist:%s" % nome)
        elif valor != SIMBOLOS[nome]["valor_esperado"]:
            b.append("valor_diverge_matriz:%s=%s" % (nome, valor))
    if len(vistos) != len(set(vistos)):
        b.append("simbolo_duplicado")
    if vistos != sorted(vistos):
        b.append("simbolos_fora_ordem_alfabetica")
    for falta in sorted(set(SIMBOLOS) - set(vistos)):
        b.append("simbolo_obrigatorio_ausente:%s" % falta)
    return _resultado(b)


def main(argv):
    if len(argv) != 2:
        print("uso: check_defconfig.py <plano.json|fragmento.config>",
              file=sys.stderr)
        return 2
    try:
        texto = Path(argv[1]).read_text()
        if argv[1].endswith(".json"):
            resultado = avaliar(json.loads(texto))
        else:
            resultado = avaliar_fragmento(texto)
    except (OSError, ValueError) as exc:
        print("erro_leitura:%s" % exc, file=sys.stderr)
        return 2
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0 if not resultado["bloqueadores"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
