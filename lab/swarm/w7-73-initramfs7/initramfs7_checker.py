#!/usr/bin/env python3
"""Checker fail-closed w7-73-initramfs7 (kernel 7.3 rodin/MT6899).

Eixo: conteudo interno do cpio (entradas/tipos/modos/links/devices),
reprodutibilidade deterministica e superficie de seguranca do early
userspace. Nao e o eixo formato/builder/root (w1-73-initramfs) nem
receita/transacao de pacote (w1-73-archpkg, w1-73-pac, w3-73-pac3).

Offline, somente leitura de manifesto JSON declarado. Nunca gera
initramfs, nunca executa mkinitcpio/dracut, nunca toca hardware.
NAO-FLASHABLE, HW=0, authorizes=false sempre.
rc0 = aceito; rc1 = fail-closed; rc2 = RECUSADO_NUNCA_EXECUTAR.
"""
import json
import re
import sys

SCHEMA = "w7-73-initramfs7/manifesto-v1"
TOP = {"schema", "kernel", "device", "soc", "nao_flashable", "hw_percent",
       "authorizes", "executes_hardware", "operacao", "estado",
       "imagem_sha256", "entradas", "reprodutibilidade", "superficie",
       "orcamento", "modulos", "firmware", "cmdline_embutido",
       "cmdline_sha256", "gates"}
ENTRADA_KEYS = {"path", "tipo", "modo", "uid", "gid", "tamanho", "sha256", "alvo"}
REPRO_KEYS = {"source_date_epoch", "ordenacao", "uid_gid_normalizados",
              "mtime_normalizado", "compressao_deterministica", "nivel_compressao"}
SUP_KEYS = {"shell_debug", "servidor_rede", "segredos_embutidos",
            "chaves_privadas", "setuid", "world_writable", "device_nodes"}
ORC_KEYS = {"tamanho_comprimido", "teto_bytes", "fallback_presente", "fallback_sha256"}
MOD_KEYS = {"versao_kernel", "vermagic_confere", "assinados", "quantidade"}
FW_KEYS = {"nome", "sha256"}
GATE_KEYS = {"id", "estado"}
GATES = ["G0-inventario-conteudo", "G1-entradas-links-devices",
         "G2-reprodutibilidade", "G3-superficie-orcamento",
         "G4-flash-autorizacao"]
TIPOS = {"arquivo", "diretorio", "symlink", "hardlink", "device"}
DEVICE_ALLOW = {"dev/console", "dev/null", "dev/zero", "dev/tty"}
# Superficie proibida dentro da imagem: segredo, chave, servidor de rede.
PROIBIDO_EXATO = {"etc/shadow", "etc/gshadow", "root/.ssh/authorized_keys"}
PROIBIDO_SUFIXO = (".key", ".pem", ".p12", ".env")
PROIBIDO_TRECHO = ("dropbear", "telnetd", "sshd", ".ssh/")
TETO_MAX = 128 * 1024 * 1024
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MODO_RE = re.compile(r"^0[0-7]{3}$")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
HOME_TRECHO = "/" + "ho" + "me" + "/"
RECUSA_TOKENS = ("fastboot", "dd if=", "/dev/block", "mkfs", "reboot",
                 "flashboot", "sp_flash", "mtkclient")


class Falha(Exception):
    def __init__(self, msg, rc=1):
        super().__init__(msg)
        self.rc = rc


def fail(msg):
    raise Falha(msg, 1)


def recusa(msg):
    raise Falha("RECUSADO_NUNCA_EXECUTAR: " + msg, 2)


def eh_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def chaves_exatas(obj, esperado, onde):
    if not isinstance(obj, dict):
        fail(f"{onde}: nao e objeto")
    if set(obj) != esperado:
        fail(f"{onde}: chaves {sorted(set(obj) ^ esperado)} divergem do schema")


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def varredura_global(m):
    for s in strings(m):
        baixo = s.lower()
        for tok in RECUSA_TOKENS:
            if tok in baixo:
                recusa(f"token perigoso {tok!r} em string do manifesto")
        if IP_RE.search(s):
            fail("IP literal em string do manifesto")
        if HOME_TRECHO in s or s.startswith("~" + "/"):
            fail("caminho de home em string do manifesto")
        if ".pyc" in baixo or "__pycache__" in baixo:
            fail("artefato .pyc em string do manifesto")


def cabecalho(m):
    chaves_exatas(m, TOP, "manifesto")
    if m["schema"] != SCHEMA:
        fail("schema divergente")
    if m["kernel"] != "7.3" or m["device"] != "rodin" or m["soc"] != "MT6899":
        fail("identidade kernel/device/soc divergente de 7.3/rodin/MT6899")
    if m["authorizes"] is not False or m["executes_hardware"] is not False:
        recusa("authorizes/executes_hardware devem ser false")
    if m["operacao"] != "auditar-conteudo":
        recusa("operacao deve ser auditar-conteudo")
    if m["nao_flashable"] is not True:
        fail("nao_flashable deve ser true (NAO-FLASHABLE)")
    if not eh_int(m["hw_percent"]) or m["hw_percent"] != 0:
        fail("hw_percent deve ser inteiro 0 (HW=0)")
    if m["estado"] not in ("desconhecido", "declarado"):
        fail("estado fora de {desconhecido, declarado}")
    chaves_exatas(m["reprodutibilidade"], REPRO_KEYS, "reprodutibilidade")
    chaves_exatas(m["superficie"], SUP_KEYS, "superficie")
    chaves_exatas(m["orcamento"], ORC_KEYS, "orcamento")
    chaves_exatas(m["modulos"], MOD_KEYS, "modulos")


def gates(m, esperado):
    g = m["gates"]
    if not isinstance(g, list) or len(g) != len(GATES):
        fail("gates: lista deve ter exatamente G0..G4")
    for item, gid in zip(g, GATES):
        chaves_exatas(item, GATE_KEYS, "gate")
        if item["id"] != gid:
            fail(f"gates fora de ordem: esperado {gid}")
        if item["estado"] != esperado[gid]:
            fail(f"gate {gid}: estado {item['estado']!r} != {esperado[gid]!r} "
                 "para este estado do manifesto (sem pular gate)")
    if g[-1]["estado"] != "blocked":
        fail("G4-flash-autorizacao sempre blocked nesta lane")


def estado_desconhecido(m):
    """Realidade atual honesta: nada afirmado sobre o conteudo."""
    if m["imagem_sha256"] is not None or m["entradas"] is not None:
        fail("desconhecido nao pode afirmar imagem/entradas")
    if m["firmware"] is not None:
        fail("desconhecido nao pode afirmar firmware")
    if m["cmdline_embutido"] is not None or m["cmdline_sha256"] is not None:
        fail("desconhecido nao pode afirmar cmdline")
    for bloco in ("reprodutibilidade", "superficie", "orcamento", "modulos"):
        if any(v is not None for v in m[bloco].values()):
            fail(f"desconhecido nao pode afirmar {bloco}")
    gates(m, {g: "blocked" for g in GATES})


def valida_entradas(m):
    entradas = m["entradas"]
    if not isinstance(entradas, list) or not 5 <= len(entradas) <= 5000:
        fail("entradas: lista de 5..5000 itens obrigatoria no declarado")
    paths = []
    for e in entradas:
        chaves_exatas(e, ENTRADA_KEYS, "entrada")
        p = e["path"]
        if not isinstance(p, str) or not p or p.startswith("/") or "\\" in p \
                or "//" in p or p.endswith("/") or ".." in p.split("/") \
                or "." in p.split("/"):
            fail(f"path invalido/nao-relativo/traversal: {p!r}")
        paths.append(p)
        if e["tipo"] not in TIPOS:
            fail(f"{p}: tipo fora do allowlist")
        if not isinstance(e["modo"], str) or not MODO_RE.match(e["modo"]):
            fail(f"{p}: modo deve ser octal 0NNN sem setuid/setgid/sticky")
        if int(e["modo"][-1]) & 2:
            fail(f"{p}: world-writable proibido no early userspace")
        if not eh_int(e["uid"]) or not eh_int(e["gid"]) \
                or e["uid"] != 0 or e["gid"] != 0:
            fail(f"{p}: uid/gid devem ser 0/0 normalizados")
        if not eh_int(e["tamanho"]) or e["tamanho"] < 0:
            fail(f"{p}: tamanho inteiro >= 0")
        if p in PROIBIDO_EXATO or p.endswith(PROIBIDO_SUFIXO) \
                or any(t in p for t in PROIBIDO_TRECHO):
            fail(f"{p}: superficie proibida dentro do initramfs")
        if e["tipo"] == "arquivo":
            if e["alvo"] is not None or not isinstance(e["sha256"], str) \
                    or not SHA_RE.match(e["sha256"]):
                fail(f"{p}: arquivo exige sha256 64hex e alvo null")
        elif e["tipo"] == "diretorio":
            if e["tamanho"] != 0 or e["sha256"] is not None or e["alvo"] is not None:
                fail(f"{p}: diretorio exige tamanho 0, sha256/alvo null")
        elif e["tipo"] == "symlink":
            alvo = e["alvo"]
            if e["sha256"] is not None or not isinstance(alvo, str) or not alvo \
                    or alvo.startswith("/") or ".." in alvo.split("/"):
                fail(f"{p}: symlink exige alvo relativo sem traversal")
        elif e["tipo"] == "hardlink":
            if e["sha256"] is not None or e["tamanho"] != 0 \
                    or not isinstance(e["alvo"], str):
                fail(f"{p}: hardlink exige alvo, tamanho 0, sha256 null")
        elif e["tipo"] == "device":
            if p not in DEVICE_ALLOW:
                fail(f"{p}: device node fora do allowlist minimo")
            if e["sha256"] is not None or e["alvo"] is not None or e["tamanho"] != 0:
                fail(f"{p}: device exige tamanho 0, sha256/alvo null")
    if len(set(paths)) != len(paths):
        fail("paths duplicados nas entradas")
    if paths != sorted(paths):
        fail("entradas fora de ordem lexicografica (determinismo do cpio)")
    por_path = {e["path"]: e for e in entradas}
    for e in entradas:
        if "/" in e["path"]:
            pai = e["path"].rsplit("/", 1)[0]
            if pai not in por_path or por_path[pai]["tipo"] != "diretorio":
                fail(f"{e['path']}: diretorio pai ausente nas entradas")
        if e["tipo"] == "hardlink":
            alvo = por_path.get(e["alvo"])
            if alvo is None or alvo["tipo"] != "arquivo":
                fail(f"{e['path']}: hardlink para alvo ausente/nao-arquivo")
    init = por_path.get("init")
    if init is None or init["tipo"] != "arquivo" or not int(init["modo"][1]) & 1:
        fail("entrada init executavel obrigatoria")
    return por_path


def estado_declarado(m):
    if not isinstance(m["imagem_sha256"], str) or not SHA_RE.match(m["imagem_sha256"]):
        fail("imagem_sha256 64hex obrigatorio no declarado")
    por_path = valida_entradas(m)

    r = m["reprodutibilidade"]
    if not eh_int(r["source_date_epoch"]) or r["source_date_epoch"] < 0:
        fail("source_date_epoch inteiro >= 0 obrigatorio")
    if r["ordenacao"] != "lexicografica":
        fail("ordenacao deve ser lexicografica")
    for k in ("uid_gid_normalizados", "mtime_normalizado",
              "compressao_deterministica"):
        if r[k] is not True:
            fail(f"reprodutibilidade.{k} deve ser true no declarado")
    if not eh_int(r["nivel_compressao"]) or not 1 <= r["nivel_compressao"] <= 19:
        fail("nivel_compressao inteiro 1..19")

    s = m["superficie"]
    for k in ("shell_debug", "servidor_rede", "segredos_embutidos",
              "chaves_privadas"):
        if s[k] is not False:
            fail(f"superficie.{k} deve ser false")
    if s["setuid"] != 0 or not eh_int(s["setuid"]):
        fail("superficie.setuid deve ser 0")
    if s["world_writable"] != 0 or not eh_int(s["world_writable"]):
        fail("superficie.world_writable deve ser 0")
    n_dev = sum(1 for e in m["entradas"] if e["tipo"] == "device")
    if not eh_int(s["device_nodes"]) or s["device_nodes"] != n_dev:
        fail("superficie.device_nodes diverge da contagem de entradas device")

    o = m["orcamento"]
    if not eh_int(o["tamanho_comprimido"]) or o["tamanho_comprimido"] <= 0:
        fail("tamanho_comprimido inteiro > 0")
    if not eh_int(o["teto_bytes"]) or not 0 < o["teto_bytes"] <= TETO_MAX:
        fail("teto_bytes inteiro em (0, 128MiB]")
    if o["tamanho_comprimido"] > o["teto_bytes"]:
        fail("imagem comprimida acima do teto declarado")
    if o["fallback_presente"] is not True:
        fail("imagem fallback obrigatoria declarada")
    if not isinstance(o["fallback_sha256"], str) \
            or not SHA_RE.match(o["fallback_sha256"]):
        fail("fallback_sha256 64hex obrigatorio")
    if o["fallback_sha256"] == m["imagem_sha256"]:
        fail("fallback nao pode ser a propria imagem (sha igual)")

    mod = m["modulos"]
    if not isinstance(mod["versao_kernel"], str) \
            or not mod["versao_kernel"].startswith("7.3"):
        fail("modulos.versao_kernel deve comecar em 7.3")
    if mod["vermagic_confere"] is not True or mod["assinados"] is not True:
        fail("modulos exigem vermagic_confere e assinados true")
    kos = [e for e in m["entradas"]
           if e["tipo"] == "arquivo" and (e["path"].endswith(".ko")
                                          or ".ko." in e["path"])]
    if not eh_int(mod["quantidade"]) or mod["quantidade"] != len(kos) \
            or mod["quantidade"] < 1:
        fail("modulos.quantidade diverge dos .ko nas entradas (minimo 1)")
    prefixo = f"usr/lib/modules/{mod['versao_kernel']}/"
    if any(not e["path"].startswith(prefixo) for e in kos):
        fail("modulo fora de usr/lib/modules/<versao_kernel>/")

    fw = m["firmware"]
    if not isinstance(fw, list) or not fw:
        fail("firmware: lista nao-vazia obrigatoria no declarado")
    nomes = []
    for item in fw:
        chaves_exatas(item, FW_KEYS, "firmware")
        nome = item["nome"]
        if not isinstance(nome, str) or not nome.startswith("usr/lib/firmware/"):
            fail("firmware.nome deve ficar sob usr/lib/firmware/")
        entrada = por_path.get(nome)
        if entrada is None or entrada["tipo"] != "arquivo":
            fail(f"firmware {nome} ausente nas entradas")
        if item["sha256"] != entrada["sha256"]:
            fail(f"firmware {nome}: sha256 diverge da entrada")
        nomes.append(nome)
    if len(set(nomes)) != len(nomes):
        fail("firmware duplicado")

    if m["cmdline_embutido"] is True:
        if not isinstance(m["cmdline_sha256"], str) \
                or not SHA_RE.match(m["cmdline_sha256"]):
            fail("cmdline embutido exige cmdline_sha256 64hex")
    elif m["cmdline_embutido"] is False:
        if m["cmdline_sha256"] is not None:
            fail("cmdline externo exige cmdline_sha256 null")
    else:
        fail("cmdline_embutido deve ser bool no declarado")

    esperado = {g: "pass-offline" for g in GATES}
    esperado[GATES[-1]] = "blocked"
    gates(m, esperado)


def check(m):
    if not isinstance(m, dict):
        fail("manifesto nao e objeto JSON")
    varredura_global(m)
    cabecalho(m)
    if m["estado"] == "desconhecido":
        estado_desconhecido(m)
    else:
        estado_declarado(m)
    return m["estado"]


def main(argv):
    if len(argv) != 2:
        print("uso: initramfs7_checker.py <manifesto.json>", file=sys.stderr)
        return 1
    try:
        with open(argv[1], encoding="utf-8") as fh:
            m = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura/JSON: {exc}")
        return 1
    try:
        estado = check(m)
    except Falha as exc:
        print(f"{'RECUSADO' if exc.rc == 2 else 'FAIL'}: {exc}")
        return exc.rc
    print(f"PASS estado={estado} NAO-FLASHABLE HW=0 authorizes=false")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
