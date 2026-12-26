"""Fatos dt12: desenho de DT schema mt6899, 44 fixes travados.

NAO-FLASHABLE, HW=0, authorizes=false. Nao escreve DTS, nao propoe
binding upstream real, nao inventa reg/clock/IRQ. Os 44 fixes sao
itens de desenho de schema (rascunho local) que teriam de fechar --
com evidencia em lane propria -- antes de qualquer discussao de
enable. Fechar item de schema nao cria driver, binding nem prova HW.
"""
BLOCKED = (
    "hw_ccf", "topckgen", "apmixedsys", "pericfg_ao", "ufscfg_ao",
    "ufscfg_pdn", "vlp_cksys", "scpsys", "pio", "ufshci", "ufsphy",
    "gpu", "dsi_drm",
)  # 12 disabled + dsi_drm ausente (w1/w2)
CLK = ("hw_ccf", "topckgen", "apmixedsys", "pericfg_ao", "vlp_cksys")
UFSCFG = ("ufscfg_ao", "ufscfg_pdn")
PROV9 = CLK + UFSCFG + ("scpsys", "pio")
REG11 = tuple(n for n in BLOCKED if n not in ("pio", "dsi_drm"))
NOIRQ11 = tuple(n for n in BLOCKED if n not in ("ufshci", "gpu"))
UFS = ("ufshci", "ufsphy", "ufscfg_ao", "ufscfg_pdn", "topckgen")
SEL = {
    "ALL": BLOCKED, "CLK": CLK, "UFSCFG": UFSCFG, "PROV9": PROV9,
    "REG11": REG11, "NOIRQ11": NOIRQ11, "UFS": UFS,
    "CLK_UFSCFG": CLK + UFSCFG,
    "PWR_CONS": ("gpu", "ufshci", "ufsphy", "dsi_drm"),
    "RESETS": UFS + ("gpu", "dsi_drm"),
    "REGNAMES": UFS + ("gpu",),
}
# (categoria, slug, palavra-chave do schema, seletor de nos)
_RAW = (
    # A esqueleto global do schema (8)
    ("esqueleto", "schema-id-rascunho-nao-upstream", "$id", "ALL"),
    ("esqueleto", "additional-properties-false", "additionalProperties", "ALL"),
    ("esqueleto", "compatible-const-mt6899", "properties.compatible", "ALL"),
    ("esqueleto", "status-enum-sem-okay", "properties.status.enum", "ALL"),
    ("esqueleto", "reg-formato-cells", "properties.reg", "ALL"),
    ("esqueleto", "clocks-formato-phandle", "properties.clocks", "ALL"),
    ("esqueleto", "interrupts-formato-spi", "properties.interrupts", "ALL"),
    ("esqueleto", "examples-so-disabled", "examples", "ALL"),
    # B binding por familia (8)
    ("binding", "binding-clock-mt6899", "$ref", "CLK"),
    ("binding", "binding-pinctrl-pio", "$ref", "pio"),
    ("binding", "binding-scpsys-power", "$ref", "scpsys"),
    ("binding", "binding-ufscfg", "$ref", "UFSCFG"),
    ("binding", "binding-ufshci", "$ref", "ufshci"),
    ("binding", "binding-ufsphy", "$ref", "ufsphy"),
    ("binding", "binding-gpu-mfg", "$ref", "gpu"),
    ("binding", "binding-dsi-drm", "$ref", "dsi_drm"),
    # C reg / endereco (7)
    ("reg", "pio-reg-ausente-sem-inventar", "required", "pio"),
    ("reg", "dsi-reg-ausente-sem-inventar", "required", "dsi_drm"),
    ("reg", "ufshci-reg-size-nao-pow2-documentado", "properties.reg", "ufshci"),
    ("reg", "gpu-reg-size-nao-pow2-documentado", "properties.reg", "gpu"),
    ("reg", "reg-alinhamento-0x1000", "properties.reg", "REG11"),
    ("reg", "address-size-cells-pai", "required", "ALL"),
    ("reg", "reg-names-quando-multiplo", "properties.reg-names", "REGNAMES"),
    # D clocks / power (8)
    ("clocks_power", "clock-names-obrigatorio", "required", "ALL"),
    ("clocks_power", "clock-cells-providers", "properties.#clock-cells", "CLK_UFSCFG"),
    ("clocks_power", "power-cells-scpsys", "properties.#power-domain-cells", "scpsys"),
    ("clocks_power", "power-domains-consumidores", "required", "PWR_CONS"),
    ("clocks_power", "resets-formato", "properties.resets", "RESETS"),
    ("clocks_power", "assigned-clocks-proibido-ate-prova", "not", "ALL"),
    ("clocks_power", "deps-clock-desconhecidas-explicitas", "allOf", "ALL"),
    ("clocks_power", "provider-phandle-sem-autorreferencia", "allOf", "PROV9"),
    # E interrupcoes (5)
    ("irq", "interrupt-parent-gic", "required", "ALL"),
    ("irq", "ufshci-nove-irq-names", "minItems", "ufshci"),
    ("irq", "gpu-tres-irq-names", "minItems", "gpu"),
    ("irq", "spi-trigger-enum", "properties.interrupts", "ALL"),
    ("irq", "irq-ausente-nao-inventar", "not", "NOIRQ11"),
    # F condicional de enable (8)
    ("condicional", "se-okay-entao-driver", "allOf", "ALL"),
    ("condicional", "se-okay-entao-binding", "allOf", "ALL"),
    ("condicional", "se-okay-entao-clocks-fechados", "allOf", "ALL"),
    ("condicional", "se-okay-entao-prova-hw", "allOf", "ALL"),
    ("condicional", "fallback-generico-proibido", "not", "ALL"),
    ("condicional", "unevaluated-properties-false", "unevaluatedProperties", "ALL"),
    ("condicional", "required-minimo", "required", "ALL"),
    ("condicional", "deprecated-props-proibidas", "not", "ALL"),
)
assert len(_RAW) == 44, len(_RAW)


def _nodes(sel):
    return list(SEL[sel]) if sel in SEL else [sel]


FIXES = tuple(
    {
        "id": f"F{i:02d}",
        "category": cat,
        "slug": slug,
        "schema_keyword": kw,
        "applies_to": _nodes(sel),
        "locked": True,
        "evidence_present": False,
    }
    for i, (cat, slug, kw, sel) in enumerate(_RAW, 1)
)
GATES = (
    "binding_mt6899_upstream", "driver_clock_mt6899", "driver_pinctrl",
    "driver_scpsys", "dsi_drm_enderecos_medidos", "deps_desconhecidas_fechadas",
    "prova_hw_73", "ok_explicito_deivison_flash",
)
# Esqueleto de schema desenhado (rascunho local, nao upstream).
SCHEMA_DRAFT = {
    "$id": "mt6899-rodin-dt12-draft",
    "type": "object",
    "additionalProperties": False,
    "unevaluatedProperties": False,
    "required": ["compatible", "status"],
    "properties": {
        "compatible": {"const": "mediatek,mt6899-draft"},
        "status": {"enum": ["disabled"]},
        "reg": {"type": "array", "minItems": 2},
        "clocks": {"type": "array", "minItems": 1},
        "clock-names": {"type": "array", "minItems": 1},
        "interrupts": {"type": "array", "minItems": 1},
        "interrupt-parent": {"type": "integer"},
    },
    "allOf": [
        {"if": {"properties": {"status": {"const": "okay"}}},
         "then": {"required": ["reg", "clocks", "clock-names"]}},
    ],
    "examples": [{"compatible": "mediatek,mt6899-draft", "status": "disabled"}],
}
FORBIDDEN = (
    "schema_desenhado_implica_binding_upstream",
    "fix_fechado_implica_driver",
    "quarenta_e_quatro_fixes_implica_prova_hw",
    "flip_unico_desbloqueia_no",
    "additional_properties_false_implica_seguro",
    "enum_sem_okay_implica_nunca_okay",
    "example_disabled_implica_testado",
    "cobertura_alta_implica_prioridade",
    "keyword_certa_implica_valor_medido",
    "reg_ausente_no_schema_implica_reg_inexistente_no_hw",
    "condicional_allof_implica_enable_permitido",
    "schema_valido_implica_autoriza_flash",
)
