# Swarm w9-73-watchdog9 — WDT implícito, nowayout, nunca armar (offline)

NAO-FLASHABLE. Veredito: `NO_GO_WATCHDOG9`, `authorizes=false`
(flash/probe/write idem), `flashable=false`, `prova_hw=0`,
`wdt_armado=false` em docs, fixtures, checker e testes. Nenhum
hardware tocado, nenhum flash/reboot, nenhuma escrita em
UFS/GPT/partição, nenhum push nesta lane (staging local).

## Eixo novo
Não há lane anterior de watchdog/WDT na 7.3 (`docs/swarm/*watchdog*`
e `*wdt*` vazios). O que existia era menção lateral: nas lanes DT o
nó `watchdog` é **implícito** (sem `status="disabled"`), com clocks
desconhecidos e `pode_okay_agora=desconhecido` — risco sinalizado,
nunca promovido, e a inferência "watchdog implícito ⇒ seguro" já
estava proibida; no defconfig, `WATCHDOG`/`MTK_WATCHDOG=y` é
proposta boot-crítica, não prova; nas lanes boot, watchdog do
bootloader e pet no kernel carecem de fonte primária. Esta lane
modela o que faltava: **o risco do implícito sem clocks e o desenho
de timeout/pretimeout/nowayout como decisão prévia ao armar** —
valores `null`, desenho não executável, **nunca armar**.

## O que entrega
1. **Estado implícito** (`estado-implicito.json`): nó `watchdog`
   `implicito_sem_disabled`, `status_explicito=null`,
   `clocks=desconhecidos`, `clocks_fechados=null`,
   `pode_okay_agora=desconhecido`, `risco=alto` recomputado pelo
   modelo (implícito+clocks desconhecidos nunca rebaixa). Handoff do
   bootloader todo `null` (`bootloader_armou`, timeout, fonte
   primária), `pet_kernel_provado=false`. 8 riscos bloqueados:
   implícito sem clocks, bootloader armou desconhecido, timeout e
   pretimeout desconhecidos, nowayout irreversível, pet ausente se
   armado, reset sem aviso, clock gated com WDT vivo.
2. **Desenho nowayout** (`desenho-nowayout.json`): 6 estados
   (`desarmado_desconhecido`, `armado`, `pet_periodico`,
   `pretimeout`, `timeout_reset`, `parado`) e 10 transições, todas
   `executavel=false`, `provado_rodin=false`. A transição
   `armado→parado` é condicional ao nowayout: com `nowayout=null`
   ela é **indecidida** (`None` no modelo), com nowayout ligado ela
   não existe — por isso decidir e registrar nowayout vem antes de
   qualquer armar futuro. `pretimeout→parado` e saídas de
   `timeout_reset` são proibidas no desenho. 8 gates para armar,
   todos `false` (clocks/timeout/pretimeout por fonte primária,
   nowayout decidido, handoff conhecido, pet provado offline,
   janela HW autorizada, OK explícito do Deivison).
3. **Timeout/pretimeout `null`** nos três docs: relação
   `pretimeout < timeout` só como desenho genérico
   (`relacao_timeout(None, None) is None`); importar valor de
   vendor/outro SoC é proibição explícita.
4. **Proibições** (`proibicoes.json`): 12 bloqueadas — armar, pet,
   set timeout/pretimeout/nowayout, `status="okay"` no nó, abrir o
   device de watchdog, ioctl de controle, escrita sysfs, desarmar,
   testar timeout/reset, importar timeout vendor — mais ações
   proibidas incl. flash/reboot/fastboot/UFS/GPT.

## Checker e testes
Módulos únicos prefixados `watchdog9_` (`watchdog9_modelo.py`,
`watchdog9_checker.py`). Checker fail-closed multi-doc: chaves
exatas, bools estritos (`0`/`"false"` não passam, `prova_hw=false`
não é `0`, `nowayout=0` não é `null`), identidade
lane/kernel/SoC, ordem/conjunto exatos de riscos/estados/
transições/proibições, risco recomputado, transições conferidas
contra o modelo, gates todos fechados, política nunca-armar,
cross-checks (timeout/pretimeout/nowayout `null` exigem proibição
de set; implícito exige proibição de armar; clocks desconhecidos
exigem proibição de okay) e anti-contrabando em texto livre
(device/ioctl/valor de timeout/comando). Saída sempre
`authorizes=false`, `wdt_armado=false`, timeout/pretimeout/nowayout
`null`; rc 0=PASS_NO_GO, 1=FAIL, 2=erro. 33 fixtures negativas em
`fixtures/`, todas FAIL com o código esperado; 18 testes.

```bash
python3 -B lab/swarm/w9-73-watchdog9/watchdog9_checker.py
python3 -B -m unittest tests/test_swarm_w9_73_watchdog9.py -v
```

## Próximos passos (fora desta lane)
Só com fonte primária (DTS/binding/clocks do MT6899, handoff do
bootloader) + decisão registrada de nowayout + janela HW autorizada
e OK explícito do Deivison algum valor pode sair de `null` e o WDT
poderia ser armado — em lane própria, nunca nesta. Implícito
continua não significando seguro.

Owns: `lab/swarm/w9-73-watchdog9/**`, `docs/swarm/w9-73-watchdog9.md`,
`tests/test_swarm_w9_73_watchdog9.py`. NAO-FLASHABLE, HW=0.
