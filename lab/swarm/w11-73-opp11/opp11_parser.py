"""Parser desenho (subset fail-closed) de tabela operating-points-v2.

Gramatica aceita, e somente ela:

    [label:] operating-points-v2 {
        compatible = "operating-points-v2";
        opp-shared;
        status = "disabled";
        opp-<hz> { opp-hz = /bits/ 64 <hz>; };
        ... exatamente piso+teto da policy, ordem crescente ...
    };

Tudo fora disso e erro (nunca ignorado/corrigido em silencio):
propriedade desconhecida, duplicada, referencia &label, #include,
hex/sufixo/negativo, opp-microvolt (quarentena), OPP intermediario
(sem coleta HW), status != disabled, lixo apos a tabela.
Tensao por OPP sai sempre None; consulta fora dos endpoints levanta
erro em vez de interpolar/extrapolar/aproximar.
"""
import re
import sys

try:
    from opp11_model import POLICIES, ESTADO_TENSAO, PROP_QUARENTENA
except ImportError:  # import como pacote de testes via importlib
    POLICIES = {
        "policy0": {"cpus": (0, 1, 2, 3), "piso_mhz": 300, "teto_mhz": 2100},
        "policy4": {"cpus": (4, 5, 6), "piso_mhz": 400, "teto_mhz": 3000},
        "policy7": {"cpus": (7,), "piso_mhz": 1000, "teto_mhz": 3250},
    }
    ESTADO_TENSAO = "lacuna_sem_extrapolar"
    PROP_QUARENTENA = "opp-microvolt"


class Opp11Error(ValueError):
    def __init__(self, codigo, detalhe=""):
        super().__init__(f"{codigo}: {detalhe}" if detalhe else codigo)
        self.codigo = codigo


_TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<comentario>//[^\n]*|/\*.*?\*/)
  | (?P<bits>/bits/)
  | (?P<string>"[^"\\\n]*")
  | (?P<ident>[A-Za-z_][A-Za-z0-9_,.+@-]*)
  | (?P<numero>[0-9]+)
  | (?P<simbolo>[{}=;:<>\[\](),&!#+\-*/])
""", re.VERBOSE | re.DOTALL)


def _tokenizar(texto):
    if type(texto) is not str or not texto.strip():
        raise Opp11Error("entrada_vazia_ou_tipo", type(texto).__name__)
    if "\x00" in texto:
        raise Opp11Error("nul_na_entrada")
    toks, pos = [], 0
    while pos < len(texto):
        m = _TOKEN_RE.match(texto, pos)
        if not m:
            raise Opp11Error("caractere_invalido", repr(texto[pos:pos + 12]))
        pos = m.end()
        kind = m.lastgroup
        if kind in ("ws", "comentario"):
            continue
        toks.append((kind, m.group()))
    # comentario /* sem fechar cai em simbolo solto e falha na gramatica
    return toks


class _Cursor:
    def __init__(self, toks):
        self.toks, self.i = toks, 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def next(self, codigo="fim_inesperado"):
        if self.i >= len(self.toks):
            raise Opp11Error(codigo)
        tok = self.toks[self.i]
        self.i += 1
        return tok

    def esperar(self, kind, valor=None, codigo="sintaxe"):
        k, v = self.next(codigo)
        if k != kind or (valor is not None and v != valor):
            raise Opp11Error(codigo, f"esperado {kind} {valor!r}, veio {k} {v!r}")
        return v


def _hz_decimal(tok):
    # decimal puro, sem zero a esquerda (exceto o proprio zero, que
    # depois falha na faixa), sem estourar 64 bits
    if len(tok) > 1 and tok.startswith("0"):
        raise Opp11Error("hz_zero_a_esquerda", tok)
    valor = int(tok)
    if valor > 2**64 - 1:
        raise Opp11Error("hz_overflow_64", tok)
    return valor


def parse_opp_table(texto, policy):
    if type(policy) is not str or policy not in POLICIES:
        raise Opp11Error("policy_desconhecida", repr(policy))
    cur = _Cursor(_tokenizar(texto))
    # label opcional: ident ':' -- mas 'operating-points-v2' sem label
    k, v = cur.peek()
    if k == "ident" and v != "operating-points-v2":
        cur.next()
        cur.esperar("simbolo", ":", "label_sem_dois_pontos")
    cur.esperar("ident", "operating-points-v2", "node_nao_operating_points_v2")
    cur.esperar("simbolo", "{", "sem_abre_chave")

    props, opps = {}, []
    while True:
        k, v = cur.peek()
        if (k, v) == ("simbolo", "}"):
            cur.next()
            break
        if k is None:
            raise Opp11Error("tabela_sem_fecha_chave")
        if k != "ident":
            raise Opp11Error("item_invalido_na_tabela", repr(v))
        nome = cur.next()[1]
        if nome == PROP_QUARENTENA:
            raise Opp11Error("tensao_quarentena", "opp-microvolt sem fonte primaria")
        if nome.startswith("opp-") and nome not in ("opp-shared",):
            opps.append(_parse_opp_node(cur, nome))
            continue
        if nome not in ("compatible", "opp-shared", "status"):
            raise Opp11Error("propriedade_desconhecida", nome)
        if nome in props:
            raise Opp11Error("propriedade_duplicada", nome)
        if nome == "opp-shared":
            cur.esperar("simbolo", ";", "opp_shared_com_valor_ou_sem_ponto_e_virgula")
            props[nome] = True
        else:
            cur.esperar("simbolo", "=", "prop_sem_igual")
            valor = cur.esperar("string", None, "prop_nao_string")
            cur.esperar("simbolo", ";", "prop_sem_ponto_e_virgula")
            props[nome] = valor[1:-1]

    cur.esperar("simbolo", ";", "tabela_sem_ponto_e_virgula")
    if cur.i != len(cur.toks):
        raise Opp11Error("lixo_apos_tabela", repr(cur.peek()[1]))

    if props.get("compatible") != "operating-points-v2":
        raise Opp11Error("compatible_invalido", repr(props.get("compatible")))
    if props.get("opp-shared") is not True:
        raise Opp11Error("opp_shared_ausente")
    if props.get("status") != "disabled":
        raise Opp11Error("status_nao_disabled", repr(props.get("status")))

    spec = POLICIES[policy]
    esperado = [spec["piso_mhz"] * 10**6, spec["teto_mhz"] * 10**6]
    hz_list = [o["hz"] for o in opps]
    if hz_list != sorted(hz_list) or len(set(hz_list)) != len(hz_list):
        raise Opp11Error("opp_fora_de_ordem_ou_duplicado", repr(hz_list))
    for hz in hz_list:
        if hz % 10**6:
            raise Opp11Error("hz_nao_multiplo_de_mhz", str(hz))
        if hz not in esperado:
            if esperado[0] < hz < esperado[1]:
                raise Opp11Error("opp_intermediario_sem_coleta", str(hz))
            raise Opp11Error("opp_fora_dos_endpoints", str(hz))
    if hz_list != esperado:
        raise Opp11Error("endpoints_incompletos", repr(hz_list))

    return {
        "policy": policy,
        "cpus": list(spec["cpus"]),
        "compatible": "operating-points-v2",
        "opp_shared": True,
        "status": "disabled",
        "opps": [{"hz": hz, "mhz": hz // 10**6, "tensao_uv": None,
                  "opp_microvolt": None, "estado_tensao": ESTADO_TENSAO}
                 for hz in hz_list],
        "flashable": False, "executar": False, "authorizes": False,
        "enable_liberado": False, "hw_validado_pct": 0,
        "acoes_permitidas": [],
    }


def _parse_opp_node(cur, nome):
    m = re.fullmatch(r"opp-([0-9]+)", nome)
    if not m:
        raise Opp11Error("node_opp_malformado", nome)
    hz_nome = _hz_decimal(m.group(1))
    cur.esperar("simbolo", "{", "opp_sem_abre_chave")
    hz = None
    while True:
        k, v = cur.peek()
        if (k, v) == ("simbolo", "}"):
            cur.next()
            break
        if k is None:
            raise Opp11Error("opp_sem_fecha_chave", nome)
        if k != "ident":
            raise Opp11Error("item_invalido_no_opp", repr(v))
        prop = cur.next()[1]
        if prop == PROP_QUARENTENA:
            raise Opp11Error("tensao_quarentena", "opp-microvolt sem fonte primaria")
        if prop != "opp-hz":
            raise Opp11Error("propriedade_opp_desconhecida", prop)
        if hz is not None:
            raise Opp11Error("opp_hz_duplicado", nome)
        cur.esperar("simbolo", "=", "opp_hz_sem_igual")
        cur.esperar("bits", "/bits/", "opp_hz_sem_bits64")
        bits = cur.esperar("numero", None, "opp_hz_sem_largura")
        if bits != "64":
            raise Opp11Error("opp_hz_largura_nao_64", bits)
        cur.esperar("simbolo", "<", "opp_hz_sem_menor")
        hz = _hz_decimal(cur.esperar("numero", None, "opp_hz_nao_decimal"))
        # segundo numero / celula extra: o proximo tem de ser '>'
        cur.esperar("simbolo", ">", "opp_hz_celulas_extras")
        cur.esperar("simbolo", ";", "opp_hz_sem_ponto_e_virgula")
    cur.esperar("simbolo", ";", "opp_sem_ponto_e_virgula")
    if hz is None:
        raise Opp11Error("opp_hz_ausente", nome)
    if hz != hz_nome:
        raise Opp11Error("opp_nome_diverge_hz", f"{nome} vs {hz}")
    return {"hz": hz}


def tensao_por_opp(tabela, hz):
    """Consulta desenho: endpoint exato -> tensao None (lacuna).

    Intermediario/fora da faixa/tipo errado = erro. Nunca interpola,
    extrapola, arredonda nem devolve vizinho/faixa de buck.
    """
    if type(tabela) is not dict or type(hz) is not int:
        raise Opp11Error("consulta_tipo_invalido", type(hz).__name__)
    for opp in tabela.get("opps", []):
        if opp.get("hz") == hz:
            return {"hz": hz, "tensao_uv": None, "opp_microvolt": None,
                    "estado_tensao": ESTADO_TENSAO}
    raise Opp11Error("sem_extrapolar", f"hz {hz} nao e endpoint parseado")


if __name__ == "__main__":
    # uso: opp11_parser.py <policy> <arquivo.dtsi>  (rc 0 ok, 1 erro)
    if len(sys.argv) != 3:
        print("uso: opp11_parser.py <policy> <arquivo>", file=sys.stderr)
        raise SystemExit(2)
    with open(sys.argv[2], encoding="utf-8") as fh:
        texto = fh.read()
    try:
        resultado = parse_opp_table(texto, sys.argv[1])
    except Opp11Error as exc:
        print(f"REJEITADO {exc}", file=sys.stderr)
        raise SystemExit(1)
    print(f"OK {resultado['policy']} opps={[o['mhz'] for o in resultado['opps']]} "
          f"tensao_uv=null authorizes=false")
