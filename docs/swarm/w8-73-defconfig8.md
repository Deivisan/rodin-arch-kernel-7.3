# w8-73-defconfig8 (7.3, offline HW=0, NAO-FLASHABLE) — álgebra de composição de fragmentos

Owns: `lab/swarm/w8-73-defconfig8/**`, `docs/swarm/w8-73-defconfig8.md`,
`tests/test_swarm_w8_73_defconfig8.py`. Zero HW/flash/reboot/fastboot/
UFS-write/merge-main/force-push/build completo. `executar=false`,
`authorizes=false`, `flashable=false`, `nao_flashable=true` são
invariantes do checker; o teto é pedir revisão.

## Eixo novo (vs defconfig anteriores)

`w1-73-defconfig` validou um fragmento único contra allowlist de
símbolos/valores; as lanes cfg trataram decisões RR, inventário de
consumidores e custo tamanho/boot × risco. Esta lane não redecide
símbolo nenhum: modela a **composição** de fragmentos em camadas, que
é onde um defconfig real quebra em silêncio — a camada genérica liga
`DEVMEM=y`, o hardening precisa desligar, e ninguém percebe se a
ordem de merge inverter ou se o desligamento for só ausência.

Semântica (merge de fragmentos estilo `merge_config.sh`):

- camadas em ordem fixa de precedência: `base-arch` → `rodin-soc` →
  `rodin-hardening` → `rodin-selo`; última atribuição vence;
- **ausência não sobrescreve**: símbolo omitido numa camada mantém o
  valor anterior (o erro clássico de "apaguei a linha, desligou");
- **`n` explícito (not-set) sobrescreve** `y`/`m` anteriores;
- duplicado dentro da mesma camada é ambíguo e bloqueia; conflito
  entre camadas só passa declarado com vencedor, valor final e
  camadas derrotadas exatos;
- o resolvido declarado (valor + camada de origem de cada símbolo) e
  o hash SHA-256 do texto canônico resolvido (ordenado, `not-set`
  como comentário, string entre aspas, newline final) precisam bater
  com o calculado — declarar não basta;
- invariantes valem para o **final resolvido**, não por camada:
  `DEVMEM=n`, `DEBUG_INFO=n`, `STRICT_DEVMEM=y`, boot-críticos `=y`
  (incl. `USB_MTU3` promovido de `m` no soc para `y` no hardening),
  `SND_SOC_MEDIATEK=m`, `NR_CPUS=8`, selo em `LOCALVERSION`;
- idempotência conferida: recompor o resolvido como camada única
  reproduz o mesmo hash, sem conflito novo.

## Checker e vereditos

`defconfig8_checker.py` fail-closed: chaves exatas do plano/camada/
atribuição, flags só em tipo estrito (`0`/`"false"`/`true` em `hw`
bloqueiam), identidade lane/kernel/device/soc exata, `acoes_agora=[]`,
proibidos exatos sem duplicar, ordem de camadas e de atribuições,
símbolo fora da tabela de tipos bloqueia, bool com `m` bloqueia,
contrabando (IP, caminho home, token de execução) em valor string
bloqueia. Teto:
`COMPOSICAO_PROPOSTA_PEDIR_REVISAO_EXECUCAO_PROIBIDA`; senão
`BLOQUEADO_DEFCONFIG8_7_3` + bloqueadores nomeados. Exit 0 só no
teto, 1 bloqueado, 2 erro de leitura/uso.

Fixtures: 1 pass (4 conflitos reais declarados: `DEBUG_INFO`,
`DEVMEM`, `SND_SOC_MEDIATEK`, `USB_MTU3`) + 22 fails de 1 defeito.
Mutações semânticas recalculam resolvido/conflitos/hash no gerador,
para o bloqueio vir da regra violada e não de hash desatualizado —
ex.: `DEVMEM` final `y` com hash coerente continua bloqueado.

## Gates futuros (fora desta lane)

1. Conferir tipos/depends de cada símbolo no Kconfig 7.3 real e
   registrar hash da árvore — tabela de tipos muda só via revisão.
2. Rodar o merge real offline em lane separada e diffar o `.config`
   resultante contra o resolvido/hash daqui (divergência = achado,
   ex.: `select` silencioso re-ligando símbolo desligado).
3. Compilação/boot só com OK explícito do Deivison em lane própria;
   esta lane nunca autoriza flash/reboot/UFS.
