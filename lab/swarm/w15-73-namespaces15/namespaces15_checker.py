"""Checker fail-closed do desenho de namespaces (w15-73-namespaces15).

Teto: bloqueado-nenhum-gate-cumprido-nao-flashable. Presenca null e
zero namespace/container criado sao o estado honesto; tabela perfeita
nao autoriza criar namespace, container, boot ou flash.
Uso: namespaces15_checker.py [matriz.json]  (exit 0 = teto ok)
"""
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from namespaces15_policy import (  # noqa: E402
    ACOES_PROIBIDAS, DECISAO, GATES, KERNEL, LANE,
    LANE_CGROUP_REFERENCIA, LANE_LSM_REFERENCIA, TIPOS, VEREDITO_TETO,
)

TOP_KEYS = {
    "lane", "kernel", "dispositivo", "soc", "flashable", "authorizes",
    "hw", "rc", "placar", "gates", "gates_cumpridos", "veredito",
    "presenca", "tipos", "container", "relacao", "politica",
    "decisao_desenho", "resumo", "acoes_proibidas", "acoes_agora",
    "lacunas",
}
PRESENCA_KEYS = {
    "config_namespaces", "config_uts_ns", "config_ipc_ns",
    "config_user_ns", "config_pid_ns", "config_net_ns", "config_time_ns",
    "suporte_criacao_namespace", "suporte_entrada_namespace",
    "proc_self_ns", "sysctl_max_user_namespaces",
    "user_ns_nao_privilegiado",
}
CONTAINER_NULL_KEYS = {
    "runtime", "imagem", "nome", "id", "rootfs", "rede", "pid_init",
}
CONTRABANDO = ["unshare", "nsenter", "setns(", "clone_new",
               "/proc/self/ns", "docker run", "podman run",
               "systemd-nspawn", "fastboot", "/dev/block",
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

    tipos = doc["tipos"]
    if not isinstance(tipos, list) or len(tipos) != len(TIPOS):
        err("tipos deve listar os 8 tipos do desenho")
        tipos = []
    for ordem, (esperado, linha) in enumerate(zip(TIPOS, tipos)):
        if not isinstance(linha, dict) or set(linha) != {
                "ordem", "tipo", "isola_desenho", "presenca",
                "criado_agora", "exige_gates"}:
            err("tipo %d malformado" % ordem)
            continue
        if not _is_int(linha["ordem"]) or linha["ordem"] != ordem:
            err("tipo %d ordem invalida" % ordem)
        if linha["tipo"] != esperado["tipo"] \
                or linha["isola_desenho"] != esperado["isola_desenho"]:
            err("tipo %d diverge do desenho" % ordem)
        if linha["presenca"] is not None:
            err("tipo %d presenca inventada: null" % ordem)
        if not _is_bool(linha["criado_agora"]) \
                or linha["criado_agora"] is not False:
            err("tipo %d nao pode estar criado agora" % ordem)
        if not _is_bool(linha["exige_gates"]) \
                or linha["exige_gates"] is not True:
            err("tipo %d deve exigir gates" % ordem)

    container = doc["container"]
    container_keys = CONTAINER_NULL_KEYS | {
        "criado", "quantidade_criada", "processo_em_namespace_novo"}
    if not isinstance(container, dict) or set(container) != container_keys:
        err("container malformado")
    else:
        for campo in ("criado", "processo_em_namespace_novo"):
            if not _is_bool(container[campo]) \
                    or container[campo] is not False:
                err("container.%s deve ser bool false (sem container "
                    "alegado)" % campo)
        if not _is_int(container["quantidade_criada"]) \
                or container["quantidade_criada"] != 0:
            err("container.quantidade_criada deve ser int 0")
        for campo in CONTAINER_NULL_KEYS:
            if container[campo] is not None:
                err("container.%s inventado: sem container e null" % campo)

    rel = doc["relacao"]
    if not isinstance(rel, dict) \
            or rel.get("lane_cgroup_referencia") != LANE_CGROUP_REFERENCIA \
            or rel.get("lane_lsm_referencia") != LANE_LSM_REFERENCIA:
        err("relacao deve referenciar cgroup9 e lsm9")
    if isinstance(rel, dict):
        resto = {k: v for k, v in rel.items()
                 if k not in ("lane_cgroup_referencia",
                              "lane_lsm_referencia")}
        _bool_exato(resto, {
            "duplica_cgroup9": False,
            "duplica_lsm9": False,
            "namespace_eh_container": False,
            "namespace_sozinho_eh_fronteira_seguranca": False,
            "container_exige_mais_que_namespace": True,
            "namespace_substitui_cgroup": False,
            "namespace_substitui_lsm": False,
        }, "relacao", err)

    _bool_exato(doc["politica"], {
        "presenca_exige_conferencia": True,
        "user_ns_exige_avaliacao_privilegio": True,
        "mapeamento_uid_exige_revisao": True,
        "rede_ns_exige_revisao": True,
        "propagacao_mount_exige_revisao": True,
        "container_agora_permitido": False,
        "atalho_flash_permitido": False,
        "atalho_boot_permitido": False,
    }, "politica", err)

    decisao = doc["decisao_desenho"]
    if not isinstance(decisao, list) or len(decisao) != len(DECISAO):
        err("decisao_desenho deve listar os cenarios do desenho")
        decisao = []
    for ordem, (esperada, linha) in enumerate(zip(DECISAO, decisao)):
        if not isinstance(linha, dict) or set(linha) != {
                "ordem", "cenario", "caminho_desenho",
                "cria_container_no_desenho", "exige_gates",
                "autorizado_agora"}:
            err("decisao %d malformada" % ordem)
            continue
        if not _is_int(linha["ordem"]) or linha["ordem"] != ordem:
            err("decisao %d ordem invalida" % ordem)
        if linha["cenario"] != esperada["cenario"] \
                or linha["caminho_desenho"] != esperada["caminho_desenho"]:
            err("decisao %d cenario/caminho divergem" % ordem)
        if not _is_bool(linha["cria_container_no_desenho"]) \
                or linha["cria_container_no_desenho"] \
                is not esperada["cria_container_no_desenho"]:
            err("decisao %d cria_container divergente" % ordem)
        if not _is_bool(linha["exige_gates"]) \
                or linha["exige_gates"] is not True:
            err("decisao %d deve exigir gates" % ordem)
        if not _is_bool(linha["autorizado_agora"]) \
                or linha["autorizado_agora"] is not False:
            err("decisao %d nao pode autorizar agora" % ordem)

    resumo = doc["resumo"]
    if not isinstance(resumo, dict) or set(resumo) != {
            "tipos", "cenarios", "autorizados_agora",
            "namespaces_criados", "containers_criados"}:
        err("resumo malformado")
    else:
        autorizados = sum(
            1 for linha in decisao
            if isinstance(linha, dict)
            and linha.get("autorizado_agora") is True)
        criados = sum(
            1 for linha in tipos
            if isinstance(linha, dict)
            and linha.get("criado_agora") is True)
        for campo, esperado in (("tipos", len(TIPOS)),
                                ("cenarios", len(DECISAO)),
                                ("autorizados_agora", autorizados),
                                ("namespaces_criados", criados),
                                ("containers_criados", 0)):
            if not _is_int(resumo[campo]) \
                    or resumo[campo] != esperado:
                err("resumo.%s nao recomputa" % campo)
        if autorizados != 0 or criados != 0:
            err("resumo deve recomputar para zero criado/autorizado")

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
        Path(__file__).resolve().parent / "namespaces15_matriz.json"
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
          "sem container alegado")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
