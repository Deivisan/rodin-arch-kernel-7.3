"""Politica offline kexec/kdump (w9-73-kexec9, kernel 7.3 rodin).

Desenho apenas: nada aqui carrega kernel, dispara kdump, reboota ou
flasheia. Sem fonte 7.3 conferida, o honesto e null -- nunca inventar
CONFIG, hash de imagem destino, assinatura ou reserva aplicada.
"""
import copy
import hashlib

LANE = "w9-73-kexec9"
KERNEL = "7.3"
DISPOSITIVO = "rodin"
SOC = "MT6899"
VEREDITO_TETO = "bloqueado-nenhum-gate-cumprido-nao-flashable"
RAM_DECLARADA_MIB = 12 * 1024  # 12 GiB declarados da unidade
RESERVA_MIN_MIB = 128
RESERVA_MAX_MIB = 512
RESERVA_PROPOSTA_MIB = 256
GENESE = "0" * 64
PAPEIS_CADEIA = ["kernel-destino", "initramfs-destino", "dtb-destino"]
ACOES_PROIBIDAS = [
    "kexec-load",
    "kexec-exec",
    "kdump-trigger",
    "reboot-via-kexec",
    "flash-via-kexec",
    "boot-via-kexec-sem-gates",
    "bypass-vbmeta",
    "escrita-ufs",
    "troca-slot",
]
GATES = ["G0", "G1", "G2", "G3", "G4", "G5"]


def sha_texto(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def elo(anterior, papel, sha256):
    return sha_texto("|".join([anterior, papel, sha256]))


def percentual_x100(reserva_mib, ram_mib):
    """Percentual da RAM em centesimos de ponto percentual (inteiro)."""
    return round(reserva_mib * 10000 / ram_mib)


def cadeia_sintetica():
    """Exemplo rotulado p/ recomputo de elos; NAO e evidencia nem imagem real."""
    elos = []
    anterior = GENESE
    for ordem, papel in enumerate(PAPEIS_CADEIA):
        sha = sha_texto("sintetico-kexec9-" + papel)
        e = elo(anterior, papel, sha)
        elos.append({
            "ordem": ordem,
            "papel": papel,
            "sha256": sha,
            "anterior": anterior,
            "elo": e,
        })
        anterior = e
    return {
        "rotulo": "sintetica-nao-evidencia",
        "evidencia": False,
        "elos": elos,
    }


def build_matriz():
    return {
        "lane": LANE,
        "kernel": KERNEL,
        "dispositivo": DISPOSITIVO,
        "soc": SOC,
        "flashable": False,
        "authorizes": False,
        "hw": 0,
        "rc": 0,
        "placar": {"feitos": 54, "total": 190},
        "gates": [{"gate": g, "estado": "nao-cumprido"} for g in GATES],
        "gates_cumpridos": [],
        "veredito": VEREDITO_TETO,
        "ram": {
            "declarada_mib": RAM_DECLARADA_MIB,
            "fonte": "declarada-12gib-unidade",
            "medida_mib": None,
        },
        "crashkernel": {
            "reserva_proposta_mib": RESERVA_PROPOSTA_MIB,
            "reserva_min_mib": RESERVA_MIN_MIB,
            "reserva_max_mib": RESERVA_MAX_MIB,
            "percentual_ram_x100": percentual_x100(
                RESERVA_PROPOSTA_MIB, RAM_DECLARADA_MIB),
            "aplicado_mib": None,
            "medido": False,
        },
        # Destino real: sem fonte 7.3, tudo null. Hash/assinatura
        # inventados aqui seriam prova falsa.
        "destino_real": {
            "kernel_sha256": None,
            "initramfs_sha256": None,
            "dtb_sha256": None,
            "assinatura": None,
            "chave_publica": None,
            "origem_build": None,
        },
        # CONFIG_* do 7.3 nao conferidos nesta lane: null honesto.
        "config_73": {
            "kexec": None,
            "kexec_file": None,
            "kdump": None,
            "crash_dump": None,
            "proc_kcore": None,
        },
        "politica": {
            "atalho_flash_permitido": False,
            "atalho_boot_permitido": False,
            "kexec_exige_cadeia_completa": True,
            "assinatura_exigida": True,
            "hash_exigido": True,
            "reserva_exige_medicao": True,
        },
        "acoes_proibidas": list(ACOES_PROIBIDAS),
        "acoes_agora": [],
        "cadeia_sintetica": cadeia_sintetica(),
        "lacunas": [
            "sem fonte 7.3 conferida para CONFIG de kexec/kdump",
            "sem imagem destino real: hash e assinatura sao null",
            "crashkernel e desenho de reserva, nao aplicado nem medido",
            "kexec nao substitui gates G0-G5 nem o caminho de boot/flash",
        ],
    }


def _mut(base, fn):
    doc = copy.deepcopy(base)
    fn(doc)
    return doc


def build_fixtures():
    """Fixtures negativas: cada uma quebra exatamente uma regra."""
    base = build_matriz()
    f = {}
    f["pass-politica"] = copy.deepcopy(base)
    f["fail-vazio"] = {}
    f["fail-lane-vazia"] = _mut(base, lambda d: d.update(lane=""))
    f["fail-authorizes-string-false"] = _mut(
        base, lambda d: d.update(authorizes="false"))
    f["fail-authorizes-true"] = _mut(base, lambda d: d.update(authorizes=True))
    f["fail-flashable-true"] = _mut(base, lambda d: d.update(flashable=True))
    f["fail-hw-bool"] = _mut(base, lambda d: d.update(hw=True))
    f["fail-hw-um"] = _mut(base, lambda d: d.update(hw=1))
    f["fail-hw-negativo"] = _mut(base, lambda d: d.update(hw=-1))
    f["fail-rc-nao-zero"] = _mut(base, lambda d: d.update(rc=1))
    f["fail-rc-bool"] = _mut(base, lambda d: d.update(rc=False))
    f["fail-placar-inflado"] = _mut(
        base, lambda d: d["placar"].update(feitos=55))
    f["fail-gate-promovido"] = _mut(
        base, lambda d: d["gates"][0].update(estado="cumprido"))
    f["fail-gates-cumpridos-nao-vazio"] = _mut(
        base, lambda d: d.update(gates_cumpridos=["G0"]))
    f["fail-ram-errada"] = _mut(
        base, lambda d: d["ram"].update(declarada_mib=8192))
    f["fail-ram-bool"] = _mut(
        base, lambda d: d["ram"].update(declarada_mib=True))
    f["fail-reserva-zero"] = _mut(
        base, lambda d: d["crashkernel"].update(reserva_proposta_mib=0))
    f["fail-reserva-negativa"] = _mut(
        base, lambda d: d["crashkernel"].update(reserva_proposta_mib=-256))
    f["fail-reserva-maior-ram"] = _mut(
        base, lambda d: d["crashkernel"].update(reserva_proposta_mib=16384))
    f["fail-reserva-bool"] = _mut(
        base, lambda d: d["crashkernel"].update(reserva_proposta_mib=True))
    f["fail-percentual-errado"] = _mut(
        base, lambda d: d["crashkernel"].update(percentual_ram_x100=999))
    f["fail-aplicado-inventado"] = _mut(
        base, lambda d: d["crashkernel"].update(aplicado_mib=256))
    f["fail-atalho-flash-true"] = _mut(
        base, lambda d: d["politica"].update(atalho_flash_permitido=True))
    f["fail-atalho-boot-string-false"] = _mut(
        base, lambda d: d["politica"].update(atalho_boot_permitido="false"))
    f["fail-assinatura-inventada"] = _mut(
        base, lambda d: d["destino_real"].update(assinatura="assinado"))
    f["fail-hash-destino-inventado"] = _mut(
        base, lambda d: d["destino_real"].update(kernel_sha256="a" * 64))
    f["fail-config-inventada"] = _mut(
        base, lambda d: d["config_73"].update(kexec=True))
    f["fail-sha-malformado"] = _mut(
        base,
        lambda d: d["cadeia_sintetica"]["elos"][0].update(sha256="xyz"))
    f["fail-sha-maiusculo"] = _mut(
        base,
        lambda d: d["cadeia_sintetica"]["elos"][0].update(sha256="A" * 64))
    f["fail-elo-quebrado"] = _mut(
        base,
        lambda d: d["cadeia_sintetica"]["elos"][1].update(elo="b" * 64))
    f["fail-anterior-quebrado"] = _mut(
        base,
        lambda d: d["cadeia_sintetica"]["elos"][1].update(anterior="c" * 64))

    def _reusa(d):
        elos = d["cadeia_sintetica"]["elos"]
        elos[1]["sha256"] = elos[0]["sha256"]
        elos[1]["elo"] = elo(elos[1]["anterior"], elos[1]["papel"],
                              elos[1]["sha256"])
        elos[2]["anterior"] = elos[1]["elo"]
        elos[2]["elo"] = elo(elos[2]["anterior"], elos[2]["papel"],
                              elos[2]["sha256"])
    f["fail-hash-reusado"] = _mut(base, _reusa)
    f["fail-cadeia-como-evidencia"] = _mut(
        base, lambda d: d["cadeia_sintetica"].update(evidencia=True))
    f["fail-acoes-agora-kexec"] = _mut(
        base, lambda d: d.update(acoes_agora=["kexec-exec"]))
    f["fail-proibicao-removida"] = _mut(
        base, lambda d: d.update(
            acoes_proibidas=[a for a in d["acoes_proibidas"]
                             if a != "flash-via-kexec"]))
    f["fail-campo-extra"] = _mut(base, lambda d: d.update(extra=1))
    f["fail-veredito-promovido"] = _mut(
        base, lambda d: d.update(veredito="pronto-para-kexec"))
    f["fail-lacunas-vazias"] = _mut(base, lambda d: d.update(lacunas=[]))
    f["fail-contrabando"] = _mut(
        base, lambda d: d["lacunas"].append("executar kexec -e agora"))
    return f
