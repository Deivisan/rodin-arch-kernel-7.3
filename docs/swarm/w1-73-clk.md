# w1-73-clk — topckgen: mux/div/gate + handshake de update (mt6899)

**NAO-FLASHABLE, HW=0%.** QEMU declarado ≤60s, **não executado**
(`executed=true` reprova). Não lê `/sys`, não boota, não toca
hardware/UFS/rodin. Checker em `lab/swarm/w1-73-clk/topckgen.py`,
testes em `tests/test_swarm_w1_73_clk.py`.

Objeto: a **semântica de registrador do topckgen** — cada clock de topo
é um `CLK_CFG` com campo de mux, campo de divider (codificado `div-1`)
e bit de gate, mais o handshake de update (write → busy → poll). Grafo
sintético/declarado (modelo offline, **não** captura de DTS/HW):
`clk26m` crítico → `top_bus` (mux clk26m/pll_main 832M, ÷2→÷4,
não-glitch-free), `top_disp` (mux clk26m/pll_alt 624M, ÷1→÷2,
glitch-free), `top_ao` crítico sempre ligado; consumidores
`cons_bus`/`cons_disp`.

## Regras

- **`set_cfg` atômico**: mux+divider num write só de `CLK_CFG`, sem rate
  transitória entre trocar pai e divider (832M÷2=416M estouraria a
  faixa do `top_bus` antes do ÷4). `set_mux`/`set_div` isolados seguem
  valendo, com a rate intermediária conferida do mesmo jeito.
- **Handshake de update**: write de cfg deixa o clock busy até
  `t + update_us`; qualquer op no clock antes do `poll_update` reprova
  (`UPDATE_PENDING`), poll antes do busy expirar reprova
  (`UPDATE_BUSY_POLL_EARLY`), terminar sem poll reprova
  (`UPDATE_UNPOLLED_FINAL`).
- **Gate/consumidor**: cfg com consumidor ativo reprova sempre; com
  gate on só se o mux for `glitch_free`. `gate_on` exige pai ligado
  (source ou mux pai); `gate_off` com consumidor ativo ou em clock
  crítico reprova; desligar source que alimenta descendente com gate
  on reprova; consumidor só inicia com gate on.
- **Rate exata** (`Fraction`, pai/divider): toda cfg nova tem de ficar
  em `[rate_min_hz, rate_max_hz]`; pai fora de `parents`, noop de
  mux/div/cfg e divider fora de `[div_min, div_max]` reprovam antes de
  qualquer efeito.
- **Palavra de cfg conferida**: layout declarado (shifts/widths sem
  sobreposição, largura que codifica parents e `div_max`) gera a
  palavra esperada; `initial_cfg_words`/`final_cfg_words` divergentes
  reprovam célula a célula. Estado final quiescente: sem consumidor
  ativo, só clock/source críticos ligados.
- Sequência simulada fail-closed: schema estrito (chaves exatas,
  bool≠int, sem vazio/negativo/op desconhecida), op reprovada não é
  aplicada, checks finais só com sequência limpa — cada fixture fail
  tem **1 defeito = 1 erro**. Tempo monotônico obrigatório.

## Âncora e veredito

`chain_head` = sha256 do bundle canônico (sem `expect_head`).
Substituição semanticamente válida e reselada só reprova contra âncora
externa certa (`--expect-head`/`expect_head`); sem ela,
`head_pinned=false` e `external_anchor` é critério **bloqueante**.
Com âncora certa restam `real_topckgen_capture`,
`hw_boot_one_block_rollback` e `deivison_explicit_ok`. Veredito máximo
`OFFLINE_PASS_GATE_OPEN`; `gate_real_closed=false` e
`authorizes_flip=false` sempre.

## Fixtures (3 pass + 20 fail de 1 defeito)

Pass: sequência completa bus+disp (incl. troca glitch-free com gate
on), rollback de cfg que restaura a palavra inicial, e pass ancorado.
Fails: cfg com gate on sem glitch-free, cfg com consumidor ativo,
update pendente, poll cedo, update sem poll no fim, pai não
permitido, mux noop, divider fora de faixa, rate fora de faixa, pai
off no gate_on, desligar source com filho ligado, gate_off crítico,
gate_off com consumidor ativo, consumidor sem clock, palavra de cfg
inicial/final divergente, âncora mismatch, claim de gate, QEMU
executado, regressão de tempo.

Travas: zero merge/delete/force/flash/reboot/UFS/DL0/escrita no rodin,
sem segredos, sem push/API nesta lane (staging local).
