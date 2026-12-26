"""f2fs14_gen_fixtures — gera/confere matriz.json + fixtures da lane.

Deterministico, offline, zero escrita fora da propria lane.
Uso: [--check]  (sem flag: escreve; com --check: so confere bytes)
"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from f2fs14_slots import DECISOES, REGISTRO, SLOTS  # noqa: E402

DIR = os.path.dirname(os.path.abspath(__file__))


def matriz():
    slots = []
    for nome in SLOTS:
        motivos, evidencias, desbloqueios = REGISTRO[nome]
        slots.append({
            "slot": nome,
            "valor": None,
            "motivo": sorted(motivos)[0],
            "evidencia_faltante": sorted(evidencias)[0],
            "desbloqueio": sorted(desbloqueios)[0],
        })
    return {
        "schema": "w14-73-f2fs14/v1",
        "lane": "w14-73-f2fs14",
        "kernel": "7.3",
        "estado": "NULO_HONESTO",
        "verdict": "BLOCKED",
        "authorizes": False,
        "flashable": False,
        "hw_executado": 0,
        "gates": {g: "NAO-RODADO" for g in
                  ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")},
        "desenho": {
            "decisoes": dict(DECISOES),
            "slots": slots,
            "proveniencia": None,
            "resumo": {
                "slots_total": len(slots),
                "slots_nulos": len(slots),
                "slots_preenchidos": 0,
                "decisoes_total": len(DECISOES),
            },
        },
    }


def _slot(doc, nome):
    return next(s for s in doc["desenho"]["slots"] if s["slot"] == nome)


def fixtures():
    """nome -> doc. pass-* valida; fail-* tem de reprovar/recusar."""
    base = matriz()
    out = {}

    def add(nome, mut):
        doc = copy.deepcopy(base)
        mut(doc)
        out[nome] = doc

    # Pass alternativo: motivos/evidencias/desbloqueios compativeis (2a opcao).
    def alt(doc):
        for s in doc["desenho"]["slots"]:
            motivos, evidencias, desbloqueios = REGISTRO[s["slot"]]
            s["motivo"] = sorted(motivos)[-1]
            s["evidencia_faltante"] = sorted(evidencias)[-1]
            s["desbloqueio"] = sorted(desbloqueios)[-1]
    add("pass-motivos-alternativos", alt)
    out["pass-matriz"] = copy.deepcopy(base)

    add("fail-authorizes-true", lambda d: d.update(authorizes=True))
    add("fail-authorizes-zero", lambda d: d.update(authorizes=0))
    add("fail-authorizes-string", lambda d: d.update(authorizes="false"))
    add("fail-flashable-true", lambda d: d.update(flashable=True))
    add("fail-hw-um", lambda d: d.update(hw_executado=1))
    add("fail-hw-bool", lambda d: d.update(hw_executado=False))
    add("fail-kernel-66", lambda d: d.update(kernel="6.6"))
    add("fail-schema-errado", lambda d: d.update(schema="w14-73-f2fs14/v2"))
    add("fail-estado-adotado", lambda d: d.update(estado="ADOTADO"))
    add("fail-verdict-pass", lambda d: d.update(verdict="PASS"))
    add("fail-gate-pass-inventado",
        lambda d: d["gates"].update(hw="PASS"))
    add("fail-gate-faltando", lambda d: d["gates"].pop("qemu"))
    add("fail-chave-extra-topo", lambda d: d.update(extra=1))
    add("fail-float", lambda d: d.update(hw_executado=0.0))
    add("fail-proveniencia-inventada",
        lambda d: d["desenho"].update(proveniencia="medido-no-aparelho"))
    # Relacao com rootfs RO/erofs9: desvios centrais da lane.
    add("fail-f2fs-como-rootfs",
        lambda d: d["desenho"]["decisoes"].update(
            rootfs_fs="f2fs", f2fs_como_rootfs=True))
    add("fail-rootfs-rw",
        lambda d: d["desenho"]["decisoes"].update(rootfs_modo="rw"))
    add("fail-f2fs-como-overlay-upper",
        lambda d: d["desenho"]["decisoes"].update(
            overlay_upper="f2fs", f2fs_como_overlay_upper=True))
    add("fail-f2fs-adotado-agora",
        lambda d: d["desenho"]["decisoes"].update(f2fs_adotado_agora=True))
    add("fail-mount-alegado",
        lambda d: d["desenho"]["decisoes"].update(mount_alegado=True))
    add("fail-format-alegado",
        lambda d: d["desenho"]["decisoes"].update(format_alegado=True))
    add("fail-writes-ufs-um",
        lambda d: d["desenho"]["decisoes"].update(writes_ufs=1))
    add("fail-writes-ufs-bool",
        lambda d: d["desenho"]["decisoes"].update(writes_ufs=False))
    add("fail-trim-ligado",
        lambda d: d["desenho"]["decisoes"].update(trim=True))
    add("fail-discard-ligado",
        lambda d: d["desenho"]["decisoes"].update(discard=True))
    add("fail-gc-em-ufs",
        lambda d: d["desenho"]["decisoes"].update(gc_em_ufs=True))
    add("fail-papel-rootfs",
        lambda d: d["desenho"]["decisoes"].update(
            f2fs_papel_candidato="rootfs"))
    add("fail-decisao-faltando",
        lambda d: d["desenho"]["decisoes"].pop("mount_alegado"))
    add("fail-decisao-extra",
        lambda d: d["desenho"]["decisoes"].update(swap_em_ufs=False))
    # Slots null honesto.
    add("fail-valor-particao-inventada",
        lambda d: _slot(d, "particao_alvo").update(valor="userdata"))
    add("fail-valor-tamanho-inventado",
        lambda d: _slot(d, "tamanho_bytes").update(valor=1073741824))
    add("fail-valor-mount-inventado",
        lambda d: _slot(d, "opcoes_mount_futuras").update(
            valor="background_gc=on"))
    add("fail-valor-false",
        lambda d: _slot(d, "fscrypt").update(valor=False))
    add("fail-valor-lista-vazia",
        lambda d: _slot(d, "compressao").update(valor=[]))
    add("fail-placeholder-tbd",
        lambda d: _slot(d, "politica_gc").update(valor="tbd"))
    add("fail-placeholder-vazio",
        lambda d: _slot(d, "quota_projeto").update(valor=""))
    add("fail-motivo-generico",
        lambda d: _slot(d, "particao_alvo").update(motivo="pendente"))
    add("fail-motivo-incompativel",
        lambda d: _slot(d, "criterio_aceite_hw").update(
            motivo="sem_acesso_particao"))
    add("fail-evidencia-incompativel",
        lambda d: _slot(d, "config_kernel_f2fs").update(
            evidencia_faltante="dump_tabela_particoes"))
    add("fail-desbloqueio-incompativel",
        lambda d: _slot(d, "estrategia_fsck").update(
            desbloqueio="obter_dump_particoes"))
    add("fail-slot-faltando",
        lambda d: d["desenho"].update(slots=d["desenho"]["slots"][:-1]))
    add("fail-slots-fora-de-ordem",
        lambda d: d["desenho"]["slots"].reverse())
    add("fail-slot-chave-extra",
        lambda d: _slot(d, "fscrypt").update(nota="x"))
    add("fail-resumo-mente",
        lambda d: d["desenho"]["resumo"].update(slots_preenchidos=1))
    add("fail-resumo-bool",
        lambda d: d["desenho"]["resumo"].update(slots_preenchidos=False))
    # Token perigoso: checker recusa com rc2 (comando/dispositivo).
    add("fail-token-comando-formatacao",
        lambda d: _slot(d, "opcoes_criacao_fs").update(
            valor="mkfs" + ".f2fs -f"))
    add("fail-token-dispositivo",
        lambda d: _slot(d, "particao_alvo").update(
            valor="/dev/" + "block/by-name/userdata"))
    return out


def _dump(doc):
    return json.dumps(doc, ensure_ascii=False, indent=1,
                      sort_keys=False) + "\n"


def arquivos():
    out = {"matriz.json": _dump(matriz())}
    for nome, doc in sorted(fixtures().items()):
        out[os.path.join("fixtures", nome + ".json")] = _dump(doc)
    return out


def main(argv):
    check = "--check" in argv[1:]
    if argv[1:] not in ([], ["--check"]):
        print("uso: f2fs14_gen_fixtures.py [--check]", file=sys.stderr)
        return 2
    erros = 0
    for rel, conteudo in sorted(arquivos().items()):
        caminho = os.path.join(DIR, rel)
        if check:
            try:
                with open(caminho, encoding="utf-8") as f:
                    atual = f.read()
            except OSError:
                atual = None
            if atual != conteudo:
                print(f"DIVERGE {rel}")
                erros += 1
        else:
            os.makedirs(os.path.dirname(caminho), exist_ok=True)
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(conteudo)
    total = len(arquivos())
    print(f"{'check' if check else 'gerados'}: {total} arquivos "
          f"({total - 1} fixtures), divergencias={erros}")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
