#!/usr/bin/env python3
"""Gerador deterministico de fixtures w7-73-initramfs7 (delta0).

Base valida sintetica (hashes de rotulo, nao sao fato de HW) + cada
negativa = base + 1 defeito. --check regenera em memoria e compara
byte a byte com o que esta em fixtures/ e manifest.json.
"""
import copy
import hashlib
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(AQUI, "fixtures")


def sha(rotulo):
    return hashlib.sha256(("initramfs7-sintetico:" + rotulo).encode()).hexdigest()


def ent(path, tipo, modo, tamanho=0, alvo=None):
    return {"path": path, "tipo": tipo, "modo": modo, "uid": 0, "gid": 0,
            "tamanho": tamanho,
            "sha256": sha(path) if tipo == "arquivo" else None,
            "alvo": alvo}


def entradas_base():
    fw = "usr/lib/firmware/mediatek/mt6899/scp.img"
    ko = ("usr/lib/modules/7.3.0-rodin/kernel/drivers/ufs/"
          "ufs-mediatek.ko")
    lista = [
        ent("bin", "symlink", "0755", alvo="usr/bin"),
        ent("dev", "diretorio", "0755"),
        ent("dev/console", "device", "0600"),
        ent("dev/null", "device", "0660"),
        ent("etc", "diretorio", "0755"),
        ent("etc/mkinitcpio.conf", "arquivo", "0644", 512),
        ent("init", "arquivo", "0755", 4096),
        ent("usr", "diretorio", "0755"),
        ent("usr/bin", "diretorio", "0755"),
        ent("usr/bin/busybox", "arquivo", "0755", 1048576),
        ent("usr/bin/sh", "hardlink", "0755", alvo="usr/bin/busybox"),
        ent("usr/lib", "diretorio", "0755"),
        ent("usr/lib/firmware", "diretorio", "0755"),
        ent("usr/lib/firmware/mediatek", "diretorio", "0755"),
        ent("usr/lib/firmware/mediatek/mt6899", "diretorio", "0755"),
        ent(fw, "arquivo", "0644", 262144),
        ent("usr/lib/modules", "diretorio", "0755"),
        ent("usr/lib/modules/7.3.0-rodin", "diretorio", "0755"),
        ent("usr/lib/modules/7.3.0-rodin/kernel", "diretorio", "0755"),
        ent("usr/lib/modules/7.3.0-rodin/kernel/drivers", "diretorio", "0755"),
        ent("usr/lib/modules/7.3.0-rodin/kernel/drivers/ufs", "diretorio", "0755"),
        ent(ko, "arquivo", "0644", 131072),
        ent("usr/lib/modules/7.3.0-rodin/modules.dep", "arquivo", "0644", 2048),
    ]
    return sorted(lista, key=lambda e: e["path"]), fw


GATE_IDS = ["G0-inventario-conteudo", "G1-entradas-links-devices",
            "G2-reprodutibilidade", "G3-superficie-orcamento",
            "G4-flash-autorizacao"]


def base_valida():
    entradas, fw = entradas_base()
    return {
        "schema": "w7-73-initramfs7/manifesto-v1",
        "kernel": "7.3", "device": "rodin", "soc": "MT6899",
        "nao_flashable": True, "hw_percent": 0,
        "authorizes": False, "executes_hardware": False,
        "operacao": "auditar-conteudo", "estado": "declarado",
        "imagem_sha256": sha("imagem"),
        "entradas": entradas,
        "reprodutibilidade": {
            "source_date_epoch": 0, "ordenacao": "lexicografica",
            "uid_gid_normalizados": True, "mtime_normalizado": True,
            "compressao_deterministica": True, "nivel_compressao": 19},
        "superficie": {
            "shell_debug": False, "servidor_rede": False,
            "segredos_embutidos": False, "chaves_privadas": False,
            "setuid": 0, "world_writable": 0, "device_nodes": 2},
        "orcamento": {
            "tamanho_comprimido": 8388608, "teto_bytes": 67108864,
            "fallback_presente": True, "fallback_sha256": sha("fallback")},
        "modulos": {
            "versao_kernel": "7.3.0-rodin", "vermagic_confere": True,
            "assinados": True, "quantidade": 1},
        "firmware": [{"nome": fw, "sha256": sha(fw)}],
        "cmdline_embutido": False, "cmdline_sha256": None,
        "gates": [{"id": g, "estado": "blocked" if g == GATE_IDS[-1]
                   else "pass-offline"} for g in GATE_IDS],
    }


def manifest_honesto():
    m = base_valida()
    m.update({"estado": "desconhecido", "imagem_sha256": None,
              "entradas": None, "firmware": None,
              "cmdline_embutido": None, "cmdline_sha256": None,
              "gates": [{"id": g, "estado": "blocked"} for g in GATE_IDS]})
    for bloco in ("reprodutibilidade", "superficie", "orcamento", "modulos"):
        m[bloco] = {k: None for k in m[bloco]}
    return m


def _get(m, path):
    return next(e for e in m["entradas"] if e["path"] == path)


def _add(m, entrada):
    m["entradas"].append(entrada)
    m["entradas"].sort(key=lambda e: e["path"])


def mutacoes():
    """nome -> funcao(base) aplica exatamente 1 defeito."""
    return {
        "recusa-authorizes-true": lambda m: m.update(authorizes=True),
        "recusa-executes-hardware": lambda m: m.update(executes_hardware=True),
        "recusa-operacao-flash": lambda m: m.update(operacao="flash"),
        "recusa-token-perigoso": lambda m: _add(
            m, ent("usr/bin/fastboot", "arquivo", "0755", 1024)),
        "fail-hw-percent-nao-zero": lambda m: m.update(hw_percent=10),
        "fail-hw-percent-bool": lambda m: m.update(hw_percent=True),
        "fail-kernel-66": lambda m: m.update(kernel="6.6"),
        "fail-nao-flashable-false": lambda m: m.update(nao_flashable=False),
        "fail-campo-desconhecido": lambda m: m.update(extra=1),
        "fail-entradas-nao-ordenadas": lambda m: m["entradas"].reverse(),
        "fail-path-duplicado": lambda m: _add(
            m, ent("etc/mkinitcpio.conf", "arquivo", "0644", 512)),
        "fail-path-absoluto": lambda m: _get(m, "init").update(path="/init"),
        "fail-path-traversal": lambda m: _get(
            m, "etc/mkinitcpio.conf").update(path="etc/../etc/mkinitcpio.conf"),
        "fail-setuid": lambda m: _get(m, "usr/bin/busybox").update(modo="4755"),
        "fail-world-writable": lambda m: _get(
            m, "etc/mkinitcpio.conf").update(modo="0666"),
        "fail-uid-nao-zero": lambda m: _get(m, "init").update(uid=1000),
        "fail-shadow-embutido": lambda m: _add(
            m, ent("etc/shadow", "arquivo", "0600", 256)),
        "fail-chave-privada": lambda m: _add(
            m, ent("etc/host.key", "arquivo", "0600", 256)),
        "fail-dropbear": lambda m: _add(
            m, ent("usr/bin/dropbear", "arquivo", "0755", 1024)),
        "fail-symlink-absoluto": lambda m: _get(m, "bin").update(alvo="/usr/bin"),
        "fail-hardlink-alvo-ausente": lambda m: _get(
            m, "usr/bin/sh").update(alvo="usr/bin/inexistente"),
        "fail-device-fora-allowlist": lambda m: _add(
            m, ent("dev/sda", "device", "0660")),
        "fail-init-ausente": lambda m: m.update(
            entradas=[e for e in m["entradas"] if e["path"] != "init"]),
        "fail-init-nao-executavel": lambda m: _get(m, "init").update(modo="0644"),
        "fail-pai-ausente": lambda m: m.update(entradas=[
            e for e in m["entradas"] if e["path"] != "usr/lib/firmware"]),
        "fail-sha-curto": lambda m: _get(m, "init").update(sha256="abc123"),
        "fail-modo-invalido": lambda m: _get(m, "init").update(modo="888"),
        "fail-modulo-versao-66": lambda m: m["modulos"].update(
            versao_kernel="6.6.166-rodin"),
        "fail-modulos-quantidade-diverge": lambda m: m["modulos"].update(
            quantidade=7),
        "fail-modulo-nao-assinado": lambda m: m["modulos"].update(
            assinados=False),
        "fail-firmware-sha-diverge": lambda m: m["firmware"][0].update(
            sha256=sha("outro")),
        "fail-firmware-ausente": lambda m: m["firmware"][0].update(
            nome="usr/lib/firmware/mediatek/mt6899/ausente.img"),
        "fail-reprodutibilidade-false": lambda m: m["reprodutibilidade"].update(
            mtime_normalizado=False),
        "fail-source-date-epoch-negativo": lambda m: m["reprodutibilidade"].update(
            source_date_epoch=-1),
        "fail-nivel-compressao-fora": lambda m: m["reprodutibilidade"].update(
            nivel_compressao=99),
        "fail-shell-debug": lambda m: m["superficie"].update(shell_debug=True),
        "fail-segredos-true": lambda m: m["superficie"].update(
            segredos_embutidos=True),
        "fail-device-nodes-diverge": lambda m: m["superficie"].update(
            device_nodes=9),
        "fail-orcamento-estourado": lambda m: m["orcamento"].update(
            tamanho_comprimido=999999999),
        "fail-teto-acima-limite": lambda m: m["orcamento"].update(
            teto_bytes=1073741824),
        "fail-fallback-ausente": lambda m: m["orcamento"].update(
            fallback_presente=False),
        "fail-fallback-sha-igual": lambda m: m["orcamento"].update(
            fallback_sha256=m["imagem_sha256"]),
        "fail-cmdline-sem-sha": lambda m: m.update(cmdline_embutido=True),
        "fail-g4-pass": lambda m: m["gates"][-1].update(estado="pass-offline"),
        "fail-gate-pulado": lambda m: m["gates"][1].update(estado="blocked"),
        "fail-desconhecido-com-afirmacao": lambda m: (
            m.update(estado="desconhecido")),
    }


def esperado():
    arquivos = {"01-valido-sintetico.json": base_valida()}
    for nome, fn in sorted(mutacoes().items()):
        m = copy.deepcopy(base_valida())
        fn(m)
        arquivos[nome + ".json"] = m
    return arquivos


def serializar(obj):
    return json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv):
    arquivos = esperado()
    manifesto = serializar(manifest_honesto())
    if "--check" in argv:
        erros = []
        for nome, obj in arquivos.items():
            caminho = os.path.join(FIX, nome)
            try:
                with open(caminho, encoding="utf-8") as fh:
                    atual = fh.read()
            except OSError:
                erros.append(f"ausente: {nome}")
                continue
            if atual != serializar(obj):
                erros.append(f"delta: {nome}")
        extras = set(os.listdir(FIX)) - set(arquivos)
        if extras:
            erros.append(f"extras: {sorted(extras)}")
        with open(os.path.join(AQUI, "manifest.json"), encoding="utf-8") as fh:
            if fh.read() != manifesto:
                erros.append("delta: manifest.json")
        if erros:
            print("FAIL delta0: " + "; ".join(erros))
            return 1
        print(f"PASS delta0 fixtures={len(arquivos)} manifest=honesto")
        return 0
    os.makedirs(FIX, exist_ok=True)
    for nome, obj in arquivos.items():
        with open(os.path.join(FIX, nome), "w", encoding="utf-8") as fh:
            fh.write(serializar(obj))
    with open(os.path.join(AQUI, "manifest.json"), "w", encoding="utf-8") as fh:
        fh.write(manifesto)
    print(f"geradas {len(arquivos)} fixtures + manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
