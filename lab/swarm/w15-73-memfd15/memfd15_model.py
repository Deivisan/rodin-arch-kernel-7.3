"""Modelo canonico w15-73-memfd15: desenho de presenca memfd (BLOCKED).

memfd aqui e vocabulario de perguntas, nao criacao: superficie/flag/
operacao listada nao prova presenca no rodin/MT6899 kernel 7.3, e
nenhum fd e alegado (nem criado nem nao criado: offline, sem fonte).
Toda celula de presenca/suporte fica null; fd_criado/executada/acao
ficam "NAO-ALEGADO".
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhum fd alegado")
# (nome, vocabulario): vocabulario e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("syscall_memfd_create", "memfd_create(2)"),
    ("proc_self_fd", "/proc/self/fd"),
    ("fcntl_seals", "F_ADD_SEALS/F_GET_SEALS"),
    ("shmem_backing", "shmem"),
    ("hugetlb_backing", "MFD_HUGETLB"),
    ("scm_rights_passing", "SCM_RIGHTS"),
]
CONFIG_CELULAS = ["config_shmem", "config_tmpfs", "config_hugetlb",
                  "seccomp_memfd_create", "lsm_memfd", "sysctl_vm_overcommit",
                  "evidencia_ref"]
# Flags como perguntas: nao se afirma suporte nem efeito neste kernel.
FLAGS = ["mfd_cloexec", "mfd_allow_sealing", "mfd_hugetlb",
         "mfd_noexec_seal", "mfd_exec", "mfd_huge_shift"]
OPERACOES = ["ftruncate", "write_read", "mmap_shared", "add_seals",
             "get_seals", "pass_fd_scm_rights"]
CONSUMIDORES = ["systemd", "pipewire_pulseaudio", "compositor_wayland",
                "navegador_chromium"]
REGRAS = [
    ("s1", "superficie listada nao prova syscall nem config no rodin"),
    ("s2", "flag listada nao prova suporte nem efeito da flag"),
    ("s3", "memfd desenhado nao prova fd criado nem numero de fd"),
    ("s4", "seal desenhado nao prova selo aplicado nem imutabilidade"),
    ("s5", "consumidor listado nao prova uso de memfd nem fd recebido"),
    ("s6", "memfd de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "fd inventado vira prova falsa de IPC ou buffer compartilhado"),
    ("r2", "seal assumido trata buffer mutavel como imutavel e confiavel"),
    ("r3", "exec assumido em memfd abre caminho de execucao nao provado"),
    ("r4", "hugetlb assumido dimensiona memoria sobre backing inexistente"),
    ("r5", "ausencia assumida de memfd fecha investigacao que nem abriu"),
    ("r6", "cloexec assumido vaza ou fecha fd em exec sem prova alguma"),
]


def cobertura(inv):
    """Contagem de perguntas null, nao de provas; nao move o placar."""
    return (len(inv["superficies"]) * 3
            + len(inv["configuracao"]["celulas"])
            + len(inv["flags"]) * 2
            + len(inv["operacoes"]) * 2
            + len(inv["consumidores"]) * 2)


def build_inventory():
    inv = {
        "schema": "w15-73-memfd15/v1",
        "lane": "w15-73-memfd15",
        "kernel": "7.3",
        "soc": "MT6899",
        "verdict": "BLOCKED",
        "flashable": "NAO-FLASHABLE",
        "hw_percent": 0,
        "authorizes": False,
        "placar": {"provados": 54, "total": 190},
        "legenda_null": LEGENDA_NULL,
        "superficies": [
            {"nome": n, "vocabulario": c, "presenca": None,
             "utilizavel": None, "semantica_confirmada": None,
             "evidencia_ref": None, "fd_criado": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n, c in SUPERFICIES],
        "configuracao": {
            "celulas": {c: None for c in CONFIG_CELULAS},
            "estado": "NAO-PROVADO",
            "nota": "config e politica sao perguntas: presenca null, sem fonte",
        },
        "flags": [
            {"nome": n, "suportada": None, "efeito_confirmado": None,
             "evidencia_ref": None, "fd_criado": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in FLAGS],
        "operacoes": [
            {"nome": n, "presenca": None, "semantica_confirmada": None,
             "evidencia_ref": None, "executada": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in OPERACOES],
        "consumidores": [
            {"nome": n, "presenca": None, "usa_memfd": None,
             "evidencia_ref": None, "acao_tomada": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in CONSUMIDORES],
        "regras_nao_transferencia": [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in REGRAS],
        "riscos": [{"id": i, "risco": t} for i, t in RISCOS],
        "travamento": {"flip_permitido": False,
                       "ok_explicito_deivison": False,
                       "criar_memfd_hw": False,
                       "aplicar_seal": False,
                       "executar_hw": False,
                       "bloco_unico": None, "acao_nomeada": None,
                       "data_ok": None},
    }
    inv["cobertura"] = cobertura(inv)
    return inv
