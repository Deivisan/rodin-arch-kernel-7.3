"""Modelo Landlock (desenho) p/ rodin 7.3. NAO-FLASHABLE, HW=0.

Nao duplica w9-73-lsm9 (stacking/major/permissive-enforcing/gate): aqui
o eixo e so o Landlock como sandbox nao-privilegiado auto-imposto
(ruleset + restrict_self), sem policy de sistema. Presenca no 7.3 e
null honesto: config/ABI/syscalls nao foram medidos nesta lane e
nenhum ruleset foi criado ou aplicado. O modelo so recomputa, sobre
exemplos sinteticos rotulados, invariantes de desenho do Landlock:
direito exige ABI minima, allowed_access subset de handled_access,
restrict_self exige no_new_privs (ou CAP_SYS_ADMIN, fora do desenho),
hierarquia com teto de camadas.
"""
LANE = "w14-73-landlock14"
KERNEL = "7.3"
DEVICE = "rodin/MT6899"
VEREDITO_TETO = "bloqueado-landlock-presenca-null-nao-flashable"
PLACAR = {"cumpridos": 54, "total": 190}

# Direito -> ABI minima que o introduziu (desenho cobre ate a ABI 6;
# ABI acima disso e rejeitada como fora-do-desenho, nao como inexistente).
DIREITOS_FS = {
    "execute": 1, "write_file": 1, "read_file": 1, "read_dir": 1,
    "remove_dir": 1, "remove_file": 1, "make_char": 1, "make_dir": 1,
    "make_reg": 1, "make_sock": 1, "make_fifo": 1, "make_block": 1,
    "make_sym": 1, "refer": 2, "truncate": 3, "ioctl_dev": 5,
}
DIREITOS_NET = {"bind_tcp": 4, "connect_tcp": 4}
ESCOPOS = {"abstract_unix_socket": 6, "signal": 6}
ABI_MIN, ABI_MAX_DESENHO = 1, 6
MAX_CAMADAS = 16  # teto de layers empilhadas no desenho

PROIBIDOS = sorted([
    "alegar-abi-sem-prova", "alegar-presenca-sem-prova",
    "aplicar-policy", "criar-ruleset-real", "dl0-playback",
    "fastboot", "flash", "gpt-write", "reboot",
    "restrict-self-real", "slot-switch", "ufs-write",
])
# Afirmacoes que nunca podem aparecer fora de "proibidos" (pos-NFKD).
CONTRABANDO = ("landlock-ativo", "landlock-compilado", "ruleset-aplicado",
               "sandbox-ativo", "abi-medido", "flash-autorizado")


def _conjunto_ok(valores, tabela, abi):
    """None se ok; senao motivo. Rejeita tipo errado/vazio/duplicado/
    desconhecido/direito de ABI maior que a declarada."""
    if not isinstance(valores, list):
        return "tipo"
    if len(set(map(str, valores))) != len(valores):
        return "duplicado"
    for v in valores:
        if not isinstance(v, str) or v not in tabela:
            return "desconhecido"
        if tabela[v] > abi:
            return "abi-insuficiente"
    return None


def avaliar_ruleset(abi, handled_fs, handled_net, scoped, regras,
                    no_new_privs, camadas):
    """Recomputa o veredito de desenho de um ruleset sintetico.

    Retorna "aceito-desenho" ou "rejeitado-desenho:<motivo>". Aceito e
    so desenho coerente: nao prova presenca, nao cria ruleset, nao
    aplica policy nenhuma.
    """
    if type(abi) is not int or not ABI_MIN <= abi <= ABI_MAX_DESENHO:
        return "rejeitado-desenho:abi-fora-do-desenho"
    if type(camadas) is not int or not 1 <= camadas <= MAX_CAMADAS:
        return "rejeitado-desenho:camadas"
    if no_new_privs is not True:
        # Sem no_new_privs (e sem CAP_SYS_ADMIN, fora do desenho) o
        # restrict_self falharia: desenho fail-closed exige True.
        return "rejeitado-desenho:sem-no-new-privs"
    for valores, tabela in ((handled_fs, DIREITOS_FS),
                            (handled_net, DIREITOS_NET),
                            (scoped, ESCOPOS)):
        motivo = _conjunto_ok(valores, tabela, abi)
        if motivo:
            return f"rejeitado-desenho:handled-{motivo}"
    if not handled_fs and not handled_net and not scoped:
        return "rejeitado-desenho:handled-vazio"
    if not isinstance(regras, list):
        return "rejeitado-desenho:regras-tipo"
    for r in regras:
        if not isinstance(r, dict) or set(r) != {"tipo", "allowed", "porta"}:
            return "rejeitado-desenho:regra-forma"
        if r["tipo"] == "path_beneath":
            tabela, handled = DIREITOS_FS, handled_fs
            if r["porta"] is not None:
                return "rejeitado-desenho:path-com-porta"
        elif r["tipo"] == "net_port":
            tabela, handled = DIREITOS_NET, handled_net
            if type(r["porta"]) is not int or not 1 <= r["porta"] <= 65535:
                return "rejeitado-desenho:porta"
        else:
            return "rejeitado-desenho:regra-tipo"
        motivo = _conjunto_ok(r["allowed"], tabela, abi)
        if motivo or not r["allowed"]:
            return f"rejeitado-desenho:allowed-{motivo or 'vazio'}"
        # Invariante central: allowed nunca excede handled do dominio.
        if not set(r["allowed"]) <= set(handled):
            return "rejeitado-desenho:allowed-fora-de-handled"
    return "aceito-desenho"
