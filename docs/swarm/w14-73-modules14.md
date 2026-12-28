# w14-73-modules14 (7.3, offline HW=0, NAO-FLASHABLE) — desenho de módulos

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Owns: `lab/swarm/w14-73-modules14/**`, `docs/swarm/w14-73-modules14.md`,
`tests/test_swarm_w14_73_modules14.py`. Zero HW/flash/reboot/fastboot/
UFS-write/merge-main/force-push/build/carga de módulo. `executar=false`,
`authorizes=false`, `flashable=false`, `nao_flashable=true` são
invariantes do checker; o teto é pedir revisão. Placar não muda (54/190):
desenho offline não é prova de subsistema.

## Eixo

A `w13-73-defconfig13` deixou `MODULE_SIG` como símbolo `null`
(aguardando-lane-dona, dono segurança, gate prova-lane-dona, bloqueia
promoção). Esta lane desenha o entorno de módulos **sem resolver o
null**: sem Kconfig 7.3 real, sem chave de assinatura e sem build,
ligar (`=y`) ou desligar (`=n`/not-set) seria inventar decisão.

- **Ledger null exato** (valor exatamente `None`; `"y"`/`"n"`/`"null"`/
  `""`/`0`/`false` bloqueiam): `MODULE_SIG` e `MODULE_SIG_FORCE`
  bloqueiam promoção; `MODULE_SIG_ALL`, `MODULE_SIG_HASH` (dependem da
  assinatura decidida) e `MODVERSIONS` (muda vermagic/CRC) são null
  não-bloqueantes. Apagar null do ledger bloqueia igual a resolver.
- **Vermagic não-medido**: `estado=nao_medido`, `alegado=false`,
  `string=null` e os 6 componentes (`arch`, `mod_unload`, `modversions`,
  `preempt`, `release`, `smp`) com valor `null`/`nao_alegado`. Não há
  `.ko`, build nem kernel rodando aqui; preencher qualquer componente
  por analogia com 6.6/Arch genérico é FAIL.
- **Taint não-observado**: `estado=nao_observado`, `flags_observadas=[]`.
  As consequências são só hipótese de desenho — módulo sem assinatura
  marcaria `E`, carga forçada `F`, out-of-tree `O` — nunca observação.
  Alegar taint presente **ou** kernel limpo bloqueia: os dois exigem
  kernel rodando, que esta lane não tem.
- **Nenhum módulo carregado/alegado**: `modulos_carregados=[]`,
  `modulos_alegados=[]`, `insmod`/`modprobe`/`finit_module`
  `nao_invocado`, `/proc/modules` `nao_lido`, `lsmod` `nao_executado`
  (objeto exato; qualquer desvio bloqueia). `module-load` entra nos
  proibidos.
- **`ccci_ccif` só referência**: única referência permitida é a ausência
  no 6.6 (`kernel_referencia=6.6`, `estado_referencia=ausente`,
  `papel=somente-referencia`). `estado_7_3=null` (não alega presente nem
  ausente no 7.3), `transfere_prova=false`,
  `carregamento_alegado=false`. O nome fora do campo de referência
  (contrabando em texto livre) bloqueia; referência extra/ausente também.

## Checker e vereditos

`modules14_checker.py` fail-closed: chaves exatas em todos os níveis,
flags só em tipo estrito (`0`/`"false"`/`1`/`hw=true` bloqueiam),
identidade lane/kernel/device/soc exata, `acoes_agora=[]`, proibidos
exatos, ledger/vermagic/taint/carregamento/referência idênticos à
matriz de `modules14_modelo.py`, texto livre sem token de execução/
IP/caminho-home/segredo/`.ko`. Teto:
`MODULOS_DESENHO_PROPOSTO_PEDIR_REVISAO_EXECUCAO_PROIBIDA` com
`promocao_bloqueada=true` + `nulos_bloqueantes=[MODULE_SIG,
MODULE_SIG_FORCE]`; senão `BLOQUEADO_MODULES14_7_3` + bloqueadores
nomeados. Exit 0 só no teto, 1 bloqueado, 2 erro de leitura/uso.

Fixtures: 1 pass + 31 fails de 1 defeito (flags, identidade, proibido
ausente, `MODULE_SIG` `y`/`n`/`"null"`/ausente/bloqueia-falso/gate,
vermagic string/componente/estado/alegado, taint flag/estado/
consequência, módulo carregado/alegado, insmod, proc-modules, ccci
estado-7.3/transfere-prova/papel/carregamento, referência
ausente/extra). `modules14_gen_fixtures.py` regenera `plano.json` e
fixtures a partir da matriz.

## Gates futuros (fora desta lane)

1. Conferir os 5 símbolos no Kconfig 7.3 real e decidir `MODULE_SIG`
   (+FORCE) com dono segurança — null sai do ledger só em commit de
   revisão da matriz, nunca por edição só do plano.
2. Build 7.3 real em lane própria mede vermagic e só então o desenho
   vira valor; taint só se observa com kernel rodando e OK explícito.
3. Estado de `ccci_ccif` no 7.3 se confere na árvore real (lane modem),
   não se herda da ausência 6.6. Flash/reboot/UFS/carga seguem proibidos
   sem OK explícito do Deivison.
