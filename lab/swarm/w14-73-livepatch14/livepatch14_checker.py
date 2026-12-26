"""Checker fail-closed do desenho livepatch x kexec (w14-73-livepatch14).

Teto: bloqueado-nenhum-gate-cumprido-nao-flashable. Presenca null e
zero patch aplicado sao o estado honesto; tabela de decisao perfeita
nao autoriza carregar modulo, habilitar patch, kexec, boot ou flash.
Uso: livepatch14_checker.py [matriz.json]  (exit 0 = teto bloqueado ok)
"""
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from livepatch14_policy import (  # noqa: E402
    ACOES_PROIBIDAS, DECISAO, GATES, KERNEL, LANE, LANE_KEXEC_REFERENCIA,
    VEREDITO_TETO,
)

TOP_KEYS = {
    "lane", "kernel", "dispositivo", "soc", "flashable", "authorizes",
    "hw", "rc", "placar", "gates", "gates_cumpridos", "veredito",
    "presenca", "patch", "relacao_kexec", "politica", "decisao_desenho",
    "resumo", "acoes_proibidas", "acoes_agora", "lacunas",
}
PRESENCA_KEYS = {
    "config_livepatch", "config_ftrace", "config_module_sig",
    "config_kallsyms", "interface_sysfs", "modelo_consistencia",
    "suporte_arch_arm64",
}
PATCH_NULL_KEYS = {
    "nome", "sha256", "assinatura", "chave_publica", "funcoes_alvo",
    "versao_base", "origem_build",
}
CONTRABANDO = ["insmod", "modprobe", "/sys/kernel/livepatch",
               "kexec -e", "kexec -l", "fastboot", "/dev/block",
               "flash agora", "reboot agora"]


def _is_int(v):
    return type(v) is int  # bool nao e int aqui


def _is_bool(v):
    return type(v) is bool


def _norm(s):
    return unicodedata.normalize("NFKD", s).encode(
        "ascii", "ignore").decode().lower()


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _bool_exato(obj, esperado, nome, err):
    if not isinstance(obj, dict) or set(obj) != set(esperado):
        err("%s malformado" % nome)
        return
    for campo, valor in esperado.items():
        if not _is_bool(obj[campo]) or obj[campo] is not valor:
            err("%s.%s deve ser bool %s" % (nome, campo, valor))


def validate(doc):
    erros = []

    def err(msg):
        erros.append(msg)

    if not isinstance(doc, dict) or not doc:
        return ["documento vazio ou nao-objeto"]
    if set(doc) != TOP_KEYS:
        err("chaves topo divergem: %s" % sorted(set(doc) ^ TOP_KEYS))
        return erros  # fail-closed: sem schema exato, nao segue

    if doc["lane"] != LANE or not doc["lane"]:
        err("lane invalida")
    if doc["kernel"] != KERNEL:
        err("kernel != 7.3")
    if doc["dispositivo"] != "rodin" or doc["soc"] != "MT6899":
        err("dispositivo/soc divergem")
    for campo in ("flashable", "authorizes"):
        if not _is_bool(doc[campo]) or doc[campo] is not False:
            err("%s deve ser bool false (string/true reprova)" % campo)
    if not _is_int(doc["hw"]) or doc["hw"] != 0:
        err("hw deve ser int 0 (bool/negativo/positivo reprova)")
    if not _is_int(doc["rc"]) or doc["rc"] != 0:
        err("rc deve ser int 0")
    if doc["veredito"] != VEREDITO_TETO:
        err("veredito acima do teto bloqueado")

    placar = doc["placar"]
    if not isinstance(placar, dict) or set(placar) != {"feitos", "total"} \
            or not _is_int(placar.get("feitos")) \
            or not _is_int(placar.get("total")) \
            or placar["feitos"] != 54 or placar["total"] != 190:
        err("placar deve ser int 54/190 intacto")

    gates = doc["gates"]
    if not isinstance(gates, list) or len(gates) != len(GATES):
        err("gates deve listar G0-G5")
    else:
        for esperado, g in zip(GATES, gates):
            if not isinstance(g, dict) or set(g) != {"gate", "estado"} \
                    or g["gate"] != esperado \
                    or g["estado"] != "nao-cumprido":
                err("gate %s promovido ou malformado" % esperado)
    if doc["gates_cumpridos"] != []:
        err("gates_cumpridos deve ser [] (nenhum cumprido)")

    presenca = doc["presenca"]
    if not isinstance(presenca, dict) or set(presenca) != PRESENCA_KEYS:
        err("presenca malformada")
    else:
        for campo, valor in presenca.items():
            if valor is not None:
                err("presenca.%s inventada: nao conferida e null" % campo)

    patch = doc["patch"]
    patch_keys = PATCH_NULL_KEYS | {
        "aplicado", "quantidade_aplicada", "modulo_carregado",
        "transicao_em_andamento"}
    if not isinstance(patch, dict) or set(patch) != patch_keys:
        err("patch malformado")
    else:
        for campo in ("aplicado", "modulo_carregado",
                      "transicao_em_andamento"):
            if not _is_bool(patch[campo]) or patch[campo] is not False:
                err("patch.%s deve ser bool false (sem patch aplicado)"
                    % campo)
        if not _is_int(patch["quantidade_aplicada"]) \
                or patch["quantidade_aplicada"] != 0:
            err("patch.quantidade_aplicada deve ser int 0")
        for campo in PATCH_NULL_KEYS:
            if patch[campo] is not None:
                err("patch.%s inventado: sem patch real e null" % campo)

    rel = doc["relacao_kexec"]
    if not isinstance(rel, dict) or rel.get("lane_referencia") \
            != LANE_KEXEC_REFERENCIA:
        err("relacao_kexec.lane_referencia deve ser w9-73-kexec9")
    if isinstance(rel, dict):
        resto = {k: v for k, v in rel.items() if k != "lane_referencia"}
        _bool_exato(resto, {
            "duplica_kexec9": False,
            "livepatch_substitui_kexec": False,
            "kexec_substitui_livepatch": False,
            "ambos_exigem_gates": True,
            "ambos_sao_atalho_flash": False,
            "livepatch_troca_kernel_inteiro": False,
            "kexec_corrige_sem_reboot": False,
        }, "relacao_kexec", err)

    _bool_exato(doc["politica"], {
        "assinatura_exigida": True,
        "hash_exigido": True,
        "reversibilidade_exigida": True,
        "consistencia_exigida": True,
        "presenca_exige_conferencia": True,
        "atalho_flash_permitido": False,
        "atalho_boot_permitido": False,
    }, "politica", err)

    decisao = doc["decisao_desenho"]
    if not isinstance(decisao, list) or len(decisao) != len(DECISAO):
        err("decisao_desenho deve listar os cenarios do desenho")
        decisao = []
    for ordem, (esperada, linha) in enumerate(zip(DECISAO, decisao)):
        if not isinstance(linha, dict) or set(linha) != {
                "ordem", "cenario", "caminho_desenho", "reboot_no_desenho",
                "exige_gates", "autorizado_agora"}:
            err("decisao %d malformada" % ordem)
            continue
        if not _is_int(linha["ordem"]) or linha["ordem"] != ordem:
            err("decisao %d ordem invalida" % ordem)
        if linha["cenario"] != esperada["cenario"] \
                or linha["caminho_desenho"] != esperada["caminho_desenho"]:
            err("decisao %d cenario/caminho divergem do desenho" % ordem)
        if not _is_bool(linha["reboot_no_desenho"]) \
                or linha["reboot_no_desenho"] \
                is not esperada["reboot_no_desenho"]:
            err("decisao %d reboot_no_desenho divergente" % ordem)
        if not _is_bool(linha["exige_gates"]) \
                or linha["exige_gates"] is not True:
            err("decisao %d deve exigir gates" % ordem)
        if not _is_bool(linha["autorizado_agora"]) \
                or linha["autorizado_agora"] is not False:
            err("decisao %d nao pode autorizar agora" % ordem)

    resumo = doc["resumo"]
    if not isinstance(resumo, dict) or set(resumo) != {
            "cenarios", "autorizados_agora", "patches_aplicados"}:
        err("resumo malformado")
    else:
        autorizados = sum(
            1 for linha in decisao
            if isinstance(linha, dict)
            and linha.get("autorizado_agora") is True)
        if not _is_int(resumo["cenarios"]) \
                or resumo["cenarios"] != len(DECISAO):
            err("resumo.cenarios nao recomputa")
        if not _is_int(resumo["autorizados_agora"]) \
                or resumo["autorizados_agora"] != autorizados \
                or autorizados != 0:
            err("resumo.autorizados_agora deve recomputar para 0")
        if not _is_int(resumo["patches_aplicados"]) \
                or resumo["patches_aplicados"] != 0:
            err("resumo.patches_aplicados deve ser int 0")

    if doc["acoes_proibidas"] != ACOES_PROIBIDAS:
        err("acoes_proibidas divergem da lista exata")
    if doc["acoes_agora"] != []:
        err("acoes_agora deve ser [] nesta lane")

    lacunas = doc["lacunas"]
    if not isinstance(lacunas, list) or not lacunas \
            or any(not isinstance(x, str) or not x.strip() for x in lacunas):
        err("lacunas deve ser lista nao-vazia de strings")

    for s in _strings(doc):
        ns = _norm(s)
        for token in CONTRABANDO:
            if token in ns:
                err("contrabando executavel em string: %r" % s)
    return erros


def main(argv):
    caminho = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parent / "livepatch14_matriz.json"
    try:
        bruto = caminho.read_text(encoding="utf-8")
    except OSError as exc:
        print("FAIL leitura: %s" % exc)
        return 1
    if not bruto.strip():
        print("FAIL arquivo vazio")
        return 1
    try:
        doc = json.loads(bruto)
    except json.JSONDecodeError as exc:
        print("FAIL json invalido: %s" % exc)
        return 1
    erros = validate(doc)
    if erros:
        for e in erros:
            print("FAIL %s" % e)
        return 1
    print("OK teto bloqueado: NAO-FLASHABLE HW=0 authorizes=false "
          "G0-G5 nenhum cumprido placar 54/190 presenca null "
          "sem patch aplicado")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
