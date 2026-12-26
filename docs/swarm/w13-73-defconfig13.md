# w13-73-defconfig13 (7.3, offline HW=0, NAO-FLASHABLE) — fragmento Arch, símbolos null

Owns: `lab/swarm/w13-73-defconfig13/**`, `docs/swarm/w13-73-defconfig13.md`,
`tests/test_swarm_w13_73_defconfig13.py`. Zero HW/flash/reboot/fastboot/
UFS-write/merge-main/force-push/build. `executar=false`,
`authorizes=false`, `flashable=false`, `nao_flashable=true` são
invariantes do checker; o teto é pedir revisão.

## Eixo novo (vs defconfig anteriores)

`w1-73-defconfig` validou fragmento único contra allowlist;
`w8-73-defconfig8` modelou composição em camadas. Esta lane desenha o
**fragmento Arch** (a camada distro/userspace, não a de SoC) e trata o
que as anteriores não tinham: **símbolo `null`**.

`null` não é `n`/not-set, não é ausência e não é valor. É indecisão
explícita, quarantinada num ledger próprio (`nulos[]` no plano), para
expectativas típicas de fragmento Arch genérico cuja tradução para
rodin/MT6899 7.3 ainda não foi decidida. Regras do desenho:

- símbolo null **nunca é renderizado** no fragmento (nem `=null`, nem
  `=`, nem `# CONFIG_X is not set` disfarçado) — o render levanta erro;
- apagar o null do ledger não resolve: conjunto de nulos é exato,
  ausência bloqueia igual a valor errado;
- promover null a resolvido sem revisar a matriz bloqueia (resolvidos
  e nulos são allowlists disjuntas e exatas; overlap bloqueia);
- cada null declara `motivo` (aguardando-kconfig-7.3 /
  aguardando-lane-dona / custo-tamanho-boot-nao-medido /
  hipotese-arch-generico-incompativel), `dono`, `gate` de resolução,
  `bloqueia_promocao` e evidência faltante — null sem dono/gate é
  indecisão órfã e bloqueia;
- null bloqueante **não derruba o desenho** (teto continua sendo pedir
  revisão), mas o veredito carrega `promocao_bloqueada=true` +
  `nulos_bloqueantes`: desenho aprovado nunca é fragmento pronto.

## Matriz (resumo; íntegra em defconfig13_modelo.py)

12 resolvidos `=y` (exceto selo): `ARM64`, `ARCH_MEDIATEK`, `MODULES`,
userspace Arch (`BLK_DEV_INITRD`, `DEVTMPFS[_MOUNT]`, `TMPFS`,
`CGROUPS`, `NAMESPACES`), segurança (`SECCOMP`, `STRICT_DEVMEM`) e
`LOCALVERSION="-rodin-7.3-nao-flashable"`. Todos
`verificar-7.3`: existência/tipo/depends no Kconfig real não conferidos
aqui, base 6.6 não transfere prova.

10 nulos: `ACPI`, `EFI_STUB` (hipótese Arch genérico incompatível,
bloqueiam promoção), `KEXEC`, `LOCK_DOWN_KERNEL`, `MODULE_SIG`
(aguardando lane dona/decisão, bloqueiam), `BPF_SYSCALL`,
`DEBUG_INFO_BTF`, `FTRACE` (custo não medido), `CRASH_DUMP`,
`IKCONFIG_PROC`. Ligar por analogia com Arch x86 ou desligar por
ausência são os dois erros que o ledger existe para impedir.

## Checker e vereditos

`defconfig13_checker.py` fail-closed, plano JSON (`avaliar`) e texto do
fragmento (`avaliar_fragmento`): chaves exatas, flags só em tipo
estrito (`0`/`"false"`/`1`/`hw=true` bloqueiam), identidade
lane/kernel/device/soc exata, `acoes_agora=[]`, proibidos exatos,
conjuntos resolvidos/nulos exatos e ordenados, valor/categoria/motivo/
dono/gate/bloqueia_promocao idênticos à matriz, `valor` do null
exatamente `None` (`"null"`/`"n"`/`""`/`0`/`false` bloqueiam), texto
livre sem token de execução/IP/caminho-home/segredo, SHA-256 do
fragmento renderizado conferido e nenhum null vazado no texto.
Fragmento: header NAO-FLASHABLE, LF, sem tab/espaço sobrando, newline
final única, idêntico ao render dos resolvidos. Teto:
`FRAGMENTO_ARCH_NULL_PROPOSTO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`; senão
`BLOQUEADO_DEFCONFIG13_7_3` + bloqueadores nomeados. Exit 0 só no
teto, 1 bloqueado, 2 erro de leitura/uso.

Fixtures: 1 pass + 28 fails de 1 defeito (flags, identidade, proibido
ausente, resolvido ausente/`=m`/null/categoria/justificativa/evidência
suja, selo sem NAO-FLASHABLE, null com valor `"null"`/`"n"`/`false`/`""`,
motivo/dono/gate divergentes, bloqueia_promocao falso/int, null
ausente/duplicado/também-resolvido, hash divergente).
`defconfig13_gen_fixtures.py` regenera `plano.json`,
`fragmento-arch.fragment` e fixtures a partir da matriz, recalculando
o hash nas mutações de resolvidos para o bloqueio vir da regra.

## Gates futuros (fora desta lane)

1. Conferir resolvidos e nulos no Kconfig 7.3 real (existência, tipo,
   depends/select) e registrar hash da árvore — matriz muda só via
   revisão; null resolvido sai do ledger e entra em resolvidos no
   mesmo commit de revisão, nunca por edição só do plano.
2. Medir custo tamanho/boot dos nulos de observabilidade offline e
   decidir os bloqueantes (ACPI/EFI_STUB/KEXEC/LOCK_DOWN_KERNEL/
   MODULE_SIG) com dono/gate declarados.
3. `olddefconfig`/compilação/boot só em lane própria com OK explícito
   do Deivison; esta lane nunca autoriza flash/reboot/UFS.
