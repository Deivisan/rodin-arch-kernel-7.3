"""Modelo da lane w13-73-defconfig13 (kernel 7.3, rodin/MT6899, HW=0).

Eixo novo: desenho do fragmento Arch com simbolos ``null``.
``null`` aqui NAO e ``n``/not-set, nao e ausencia e nao e valor: e um
marcador explicito de indecisao quarantinado num ledger proprio. Simbolo
null nunca e renderizado no fragmento, nunca vira not-set por omissao e
bloqueia promocao (nao bloqueia o desenho pedir revisao). Resolvido e
null sao conjuntos disjuntos, ambos em allowlist fail-closed: simbolo
fora das tabelas abaixo bloqueia, incluindo copiado de fragmento Arch
generico x86 ou de defconfig vendor sem revisao desta matriz.

Nada aqui compila, roda olddefconfig ou prova simbolo no Kconfig 7.3
real: toda evidencia segue ``verificar-7.3`` ate lane propria conferir.
NAO-FLASHABLE; authorizes=false e invariante, nao opcao.
"""
import hashlib

LANE = "w13-73-defconfig13"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "MT6899"
TETO = "FRAGMENTO_ARCH_NULL_PROPOSTO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEADO = "BLOQUEADO_DEFCONFIG13_7_3"
PROIBIDOS = ["fastboot", "flash", "force-push", "merge-main",
             "reboot", "ufs-write"]
HEADER = ("# rodin/MT6899 kernel 7.3 fragmento Arch (desenho)",
          "# NAO-FLASHABLE HW=0 authorizes=false",
          "# simbolos null NAO sao emitidos aqui; ver ledger no plano")

# simbolo -> (valor, categoria). Valor bool e "y"; string ja entre aspas.
RESOLVIDOS = {
    "ARCH_MEDIATEK": ("y", "soc"),
    "ARM64": ("y", "arch"),
    "BLK_DEV_INITRD": ("y", "userspace-arch"),
    "CGROUPS": ("y", "userspace-arch"),
    "DEVTMPFS": ("y", "userspace-arch"),
    "DEVTMPFS_MOUNT": ("y", "userspace-arch"),
    "LOCALVERSION": ('"-rodin-7.3-nao-flashable"', "identidade"),
    "MODULES": ("y", "arch"),
    "NAMESPACES": ("y", "userspace-arch"),
    "SECCOMP": ("y", "seguranca"),
    "STRICT_DEVMEM": ("y", "seguranca"),
    "TMPFS": ("y", "userspace-arch"),
}

MOTIVOS = ("aguardando-kconfig-7.3", "aguardando-lane-dona",
           "custo-tamanho-boot-nao-medido",
           "hipotese-arch-generico-incompativel")
DONOS = ("boot", "kernel-7.3", "observabilidade", "seguranca")
GATES = ("conferir-kconfig-7.3", "decisao-deivison",
         "medir-custo-offline", "prova-lane-dona")

# simbolo -> (motivo, dono, gate, bloqueia_promocao). Expectativas tipicas
# de fragmento Arch generico cuja traducao p/ rodin 7.3 esta indecidida:
# nao ligar por analogia, nao desligar por ausencia, nao fingir not-set.
NULOS = {
    "ACPI": ("hipotese-arch-generico-incompativel", "boot",
             "conferir-kconfig-7.3", True),
    "BPF_SYSCALL": ("custo-tamanho-boot-nao-medido", "observabilidade",
                    "medir-custo-offline", False),
    "CRASH_DUMP": ("aguardando-lane-dona", "kernel-7.3",
                   "prova-lane-dona", False),
    "DEBUG_INFO_BTF": ("custo-tamanho-boot-nao-medido", "observabilidade",
                       "medir-custo-offline", False),
    "EFI_STUB": ("hipotese-arch-generico-incompativel", "boot",
                 "conferir-kconfig-7.3", True),
    "FTRACE": ("custo-tamanho-boot-nao-medido", "observabilidade",
               "medir-custo-offline", False),
    "IKCONFIG_PROC": ("aguardando-kconfig-7.3", "kernel-7.3",
                      "conferir-kconfig-7.3", False),
    "KEXEC": ("aguardando-lane-dona", "boot", "decisao-deivison", True),
    "LOCK_DOWN_KERNEL": ("aguardando-lane-dona", "seguranca",
                         "decisao-deivison", True),
    "MODULE_SIG": ("aguardando-lane-dona", "seguranca",
                   "prova-lane-dona", True),
}

assert not (set(RESOLVIDOS) & set(NULOS))


def render_fragmento(resolvidos):
    """Texto canonico do fragmento: so resolvidos, ordenados, LF final.

    Levanta ValueError se algum valor for None (null vazando p/ o texto)
    ou simbolo nao for str nao-vazia; o checker captura e bloqueia.
    """
    linhas = list(HEADER)
    for item in resolvidos:
        simbolo, valor = item["simbolo"], item["valor"]
        if not isinstance(simbolo, str) or not simbolo:
            raise ValueError("simbolo-invalido")
        if valor is None:
            raise ValueError("null-renderizado:" + simbolo)
        if not isinstance(valor, str) or not valor:
            raise ValueError("valor-invalido:" + simbolo)
        linhas.append("CONFIG_%s=%s" % (simbolo, valor))
    return "\n".join(linhas) + "\n"


def fragmento_sha256(resolvidos):
    return hashlib.sha256(render_fragmento(resolvidos).encode()).hexdigest()


def plano_pass():
    """Plano de referencia (fixture pass) construido das tabelas."""
    resolvidos = [{
        "simbolo": s, "valor": v, "categoria": c,
        "justificativa": "desenho Arch rodin; verificar-7.3",
        "evidencia_faltante": "conferir Kconfig 7.3 real e depends",
    } for s, (v, c) in sorted(RESOLVIDOS.items())]
    nulos = [{
        "simbolo": s, "valor": None, "motivo": m, "dono": d, "gate": g,
        "bloqueia_promocao": b,
        "evidencia_faltante": "resolver null via gate declarado",
    } for s, (m, d, g, b) in sorted(NULOS.items())]
    return {
        "lane": LANE, "kernel": KERNEL, "device": DEVICE, "soc": SOC,
        "hw": 0, "executar": False, "authorizes": False,
        "flashable": False, "nao_flashable": True,
        "acoes_agora": [], "proibidos": list(PROIBIDOS),
        "resolvidos": resolvidos, "nulos": nulos,
        "fragmento_sha256": fragmento_sha256(resolvidos),
    }
