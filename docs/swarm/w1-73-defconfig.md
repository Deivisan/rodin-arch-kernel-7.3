# w1-73-defconfig (7.3, offline HW0, NAO-FLASHABLE) — fragmento defconfig proposto

Owns: `lab/swarm/w1-73-defconfig/**`, `docs/swarm/w1-73-defconfig.md`,
`tests/test_swarm_w1_73_defconfig.py`. Zero HW/flash/reboot/fastboot/
UFS-write/merge-main/force-push. `executar=false`/`authorizes=false`/
`flashable=false` e `nao_flashable=true` são invariantes do checker;
o teto é pedir revisão.

## Escopo e não-objetivos

Propor, como desenho auditável, o fragmento defconfig mínimo do
rodin/MT6899 para o kernel 7.3: quais símbolos, com que valor, por quê,
com que gate e que evidência falta. Não-objetivos: compilar, rodar
`olddefconfig`/`savedefconfig` contra a árvore 7.3 real, gerar
`.config`/Image/boot.img, decidir cmdline/DTB/overlay, flashar ou
promover qualquer símbolo a "provado". A base 6.6 validada em HW não
transfere prova para símbolos 7.3: todos estão
`fonte_status=verificar-7.3` até conferência no Kconfig real da árvore
7.3 (simbolos específicos de SoC, ex. pinctrl/clk MT6899, podem
substituir os genéricos da matriz — mas só via revisão da matriz, nunca
editando só o plano/fragmento).

## Matriz (resumo; íntegra em matriz.json)

20 símbolos em allowlist fail-closed — símbolo fora dela bloqueia,
incluindo inventado ou copiado de defconfig vendor sem revisão.

| Grupo | Símbolos | Regra |
|---|---|---|
| arch/soc | ARM64, ARCH_MEDIATEK, NR_CPUS=8, MTK_TIMER, WATCHDOG, MTK_WATCHDOG | boot-críticos `=y`; NR_CPUS diverge = bloqueia até DT 7.3 confirmar topologia |
| clk/pinctrl/iommu | COMMON_CLK_MEDIATEK, PINCTRL_MEDIATEK, MTK_IOMMU | `=y`, nunca `=m` (consumidores early) |
| uart | SERIAL_8250, SERIAL_8250_CONSOLE, SERIAL_8250_MTK | `=y`; console depende do 8250 |
| storage/usb/disp/thermal | MMC_MTK, USB_MTU3, PHY_MTK_TPHY, DRM_MEDIATEK, THERMAL | `=y` proposto; lane do subsistema aprova, sem teste de escrita/enumeração aqui |
| audio | SND_SOC_MEDIATEK=`m` | módulo de propósito; DL0/FS19xx/playback seguem proibidos (lane w1-73-audio) |
| segurança/identidade | STRICT_DEVMEM=`y`, LOCALVERSION=`"-rodin-7.3-nao-flashable"` | selo NAO-FLASHABLE no uname proposto |
| proibidos | DEVMEM, DEVKMEM, MODULE_FORCE_LOAD, MODULE_FORCE_UNLOAD | ligados bloqueiam; not-set explícito é o único caminho e ainda exige revisão da allowlist |

## Checker e vereditos

`check_defconfig.py` fail-closed em dois modos equivalentes — plano
JSON (`avaliar`) e texto do fragmento (`avaliar_fragmento`): chaves
exatas (campo extra bloqueia), flags só no tipo estrito (`0`/`"false"`/
`1` bloqueiam), identidade lane/kernel/device/soc exata,
`acoes_agora=[]`, proibidos ⊇ {flash, reboot, fastboot, ufs-write,
merge-main, force-push} sem duplicar, todos os 20 símbolos presentes,
ordenados, sem duplicar/desconhecer, valor válido para o tipo
(bool≠`m`, int sem zero à esquerda, string entre aspas) e idêntico ao
da matriz (boot-crítico rebaixado a `=m`, NR_CPUS ou LOCALVERSION
divergentes bloqueiam), categoria idêntica à matriz,
justificativa/evidência não-vazias e varredura de tokens de execução
(fastboot, `dd if=`, `/dev/block`, insmod, aplay…) em texto livre.
No fragmento: header NAO-FLASHABLE obrigatório, sem CRLF/tab/espaço
sobrando, newline final, linha malformada bloqueia. Teto:
`FRAGMENTO_PROPOSTO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`; senão
`BLOQUEADO_DEFCONFIG_7_3` + bloqueadores nomeados. Exit 0 só no teto,
1 bloqueado, 2 erro de leitura/uso.

Fixtures: 1 pass + 22 fails de 1 defeito (flags, ação agora, proibido
ausente, kernel 6.6, campo extra, símbolo ausente/duplicado/fora de
ordem/desconhecido, DEVMEM ligado, boot-crítico `=m`, bool `=m`,
NR_CPUS divergente/zero à esquerda, LOCALVERSION sem selo/sem aspas,
categoria divergente, justificativa vazia, evidência com token de
execução). `gen_fixtures.py` regenera fixtures e `rodin-7.3.fragment`
a partir da matriz; teste garante fragmento ≡ plano pass.

## Gates futuros (fora desta lane)

1. Conferir cada símbolo no Kconfig da árvore 7.3 real (existência,
   tipo, depends/select) e registrar hash da árvore — só então
   `fonte_status` muda, via revisão da matriz.
2. `olddefconfig` offline em lane separada, diff do `.config`
   resultante revisado símbolo a símbolo (select silencioso = achado).
3. Compilação/boot só com OK explícito do Deivison em lane própria;
   esta lane nunca autoriza flash/reboot/UFS.
