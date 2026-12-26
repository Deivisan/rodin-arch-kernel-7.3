"""Modelo opp11: constantes do desenho de parsing OPP (7.3, HW=0).

NAO-FLASHABLE. Endpoints sao os medidos no HW 6.6 citados em
w1/w3/w6-73-opp*; nao provam DVFS no 7.3. Tensao por OPP nao existe
em fonte: null, sem interpolar/extrapolar/vizinho-mais-proximo.
"""
POLICIES = {
    "policy0": {"cpus": (0, 1, 2, 3), "piso_mhz": 300, "teto_mhz": 2100},
    "policy4": {"cpus": (4, 5, 6), "piso_mhz": 400, "teto_mhz": 3000},
    "policy7": {"cpus": (7,), "piso_mhz": 1000, "teto_mhz": 3250},
}
ESTADO_TENSAO = "lacuna_sem_extrapolar"
TETO = "DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO"
PROPS_TABELA = ("compatible", "opp-shared", "status")
PROPS_OPP = ("opp-hz",)
# Propriedade conhecida mas em quarentena: presenca = erro proprio,
# nunca valor aceito (nem zero, nem faixa de buck).
PROP_QUARENTENA = "opp-microvolt"
