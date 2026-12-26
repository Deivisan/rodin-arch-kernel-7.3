# Lane w1-73-pinctrl — estados pinctrl × config elétrica (Linux 7.3)

**NAO-FLASHABLE, HW0, `authorizes=false`.** Nada testado em hardware; zero
merge/delete/force/flash/reboot/UFS/DL0/escrita no rodin; PR #44 intocado.
Ângulo novo pós w36-73-pinctrl8 (cubo pino×função×demanda, 7.631 células
contabilizadas): aqui os eixos são **estado** (`init`/`default`/`sleep`/
`idle`) e **propriedade de config**. Checker fail-closed em
`lab/swarm/w1-73-pinctrl/` (36 fixtures), gate em
`tests/test_swarm_w1_73_pinctrl.py`. PASS = forma apenas, não autoriza HW.

## Fatos herdados (lane14/pinctrl5–8, lidos no código, não no aparelho)

- Driver paris (0013): 235 pinos GPIO0–234, só mux 0, `.nfuncs=8` declarado
  com 0 funções alternativas, **235/235 `NO_EINT_SUPPORT`**, `DRV_GRP0` uniforme.
- pinfunc (0064): só 17 defines mux0 provados — GPIO 21, 22, 32, 40–43, 64,
  65, 74–76, 111, 131, 143–145. Zero define alternativo (header vendor
  `mt6899-pinfunc.h` fora do corpus), logo **mux alt = null** em toda demanda.
- EINT DTS (0090): `apirq@11ce0000`, `total-pin-number=256`, compatible
  reusado `mediatek,mt6983-eint`, `status="disabled"`; `mediatek,pins` não
  copiado. Pio também `disabled`. EINT wakeup = `forbidden-unproven`.
- Consumidores/ocupados: touch GT9916R IRQ GPIO9 + reset GPIO134; DSI TE
  GPIO10; SPMI RCS GPIO253/255 — 253/255 **fora** de `gpio-ranges 0..234`.
- Nenhum estado pinctrl definido em fonte alguma do corpus:
  `pinctrl_names`/`pinctrl-0..3`/`hog`/`states_defined=[]` nos 22 pinos e
  nas 10 demandas (`uart0..3`, `i2c`, `spi`, `dsi`, `ufs`, `spmi`, `pwm`).

## Cubo config: 22 pinos × 8 propriedades × 4 estados = 704 células

Propriedades: `function-select`, elétricas `bias-pull-up`/`bias-pull-down`/
`bias-disable`/`drive-strength`/`slew-rate`, `input-enable`, `output-value`.
Precedência (a primeira regra que casa decide), zero célula liberada:

| # | Condição | Estado | Células |
|---|---|---|---|
| 1 | pino ocupado (9/10/134/253/255) | `FORBIDDEN-CONFLICT` | 5×8×4 = **160** |
| 2 | propriedade elétrica, pino livre | `NAO-RODADO` | 17×5×4 = **340** |
| 3 | `function-select`/`input-enable`/`output-value`, estado ≠ `default` | `NAO-RODADO` | 17×3×3 = **153** |
| 4 | idem, estado `default`, pino livre | `BLOQUEADO` (mux/direção null) | 17×3 = **51** |

Total **704** (160/493 `NAO-RODADO`/51), `allowed_cells=0`. Decisões:

- **Ocupado domina tudo**: reconfigurar bias/drive do GPIO9 (IRQ do touch)
  em qualquer estado é conflito, não config — o consumidor já é dono.
- **Elétrica é `NAO-RODADO`, não `BLOQUEADO`**: `bias`/`pull_value`/
  `drive_ma`/`slew_rate` = null nos 22 pinos; sem pinfunc vendor nem
  caracterização elétrica, nem a pergunta foi rodada. Inventar
  `bias="pull-up"` ou `drive_ma=8` reprova nas fixtures.
- **`default` livre é só `BLOQUEADO`**: mux0 provado prova GPIO, não
  função alt nem direção; promover a célula a `PROVADO-MUX0` reprova.
- **Estado não-default é `NAO-RODADO`**: `init`/`sleep`/`idle` nunca foram
  definidos nem caracterizados; não é "bloqueado esperando mux", é ausência
  total de evidência de estado.

## Cubo transição: 22 pinos × 4 de-estado × 4 para-estado = 352 células

| Condição | Estado | Células |
|---|---|---|
| pino ocupado | `FORBIDDEN-CONFLICT` | 5×16 = **80** |
| livre, transição envolve `sleep` fora da diagonal | `FORBIDDEN-SLEEP-UNPROVEN` | 17×6 = **102** |
| livre, demais (incl. diagonal `sleep→sleep`) | `BLOQUEADO` | 17×10 = **170** |

Entrar/sair de `sleep` pressupõe wakeup — e wakeup via EINT é
`forbidden-unproven` (235/235 `NO_EINT_SUPPORT`, cadeia G1→G7 quebrada no
primeiro elo). Por isso transição de sleep é proibida, não só bloqueada;
a diagonal `sleep→sleep` fica `BLOQUEADO` porque nem o estado existe
(`states_defined=[]`), sem alegar wakeup. Transição entre `init`/`default`/
`idle` também é `BLOQUEADO`: sem `pinctrl_names` não há estado para onde ir.

Somando: **1.056 células novas** (704 + 352); com as 7.631 herdadas da
pinctrl8, **8.687 células contabilizadas**, só 17 `PROVADO-MUX0` herdadas,
nenhuma nova, `allowed_cells=0`.

## Gates

G1 pinfunc vendor `BLOQUEADO` · G2 mapa EINT `BLOQUEADO` · G3 wakeup/suspend
`BLOQUEADO` · G4 numeração 235×256 `BLOQUEADO` · G5 sysirq `NAO-RODADO` ·
G6 binding/dtc `NAO-RODADO` · G7 IRQ consumidor em HW `BLOQUEADO` · G8
conflito mux/demanda `BLOQUEADO` · G9 sinal→pino/mux `BLOQUEADO` · G10 cubo
pino×função×demanda `BLOQUEADO` · **G11 estados/transições pinctrl
`BLOQUEADO`** (novo: só abre com `pinctrl_names` + estados provados por
demanda, sem conflito com ocupados e sem wakeup EINT) · **G12 config
elétrica `NAO-RODADO`** (novo: exige caracterização bias/drive/slew por
pino). Checker: `python3 lab/swarm/w1-73-pinctrl/check_pinctrl.py
--fixtures` (36/36) e `python3 -B -m unittest
tests.test_swarm_w1_73_pinctrl`. Matriz regenerável por `gen_matrix.py`
(determinístico); o checker recomputa cada célula de forma independente e
reprova divergência, célula liberada, estado/bias/drive inventado, gate
aberto, chave extra, bool disfarçado de int ou `authorizes=true`.

## Travas

NAO-FLASHABLE, HW0, `authorizes=false`: zero merge/delete/force/flash/
reboot/UFS/DL0/escrita no rodin; PR #44 intocado. PASS = forma apenas.
