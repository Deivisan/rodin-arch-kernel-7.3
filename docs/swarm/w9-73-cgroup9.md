# w9-73-cgroup9 — cgroup v2: controllers, delegação systemd, limites, pressão vs zram (BLOCKED)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, verdict BLOCKED, `authorizes=false`, placar
54/190, zero escrita em cgroupfs, zero limite aplicado.** Owns
`lab/swarm/w9-73-cgroup9/**`, este doc, `tests/test_swarm_w9_73_cgroup9.py`.
Kernel 7.3, rodin/MT6899. Staging local, sem push/flash.

## Eixo novo

Não havia lane `docs/swarm/*cgroup*` no repo (só menção a cgroup-skb de
contabilização por app em `w3-73-net3.md`, eixo de rede/BPF). Nenhuma
lane perguntou como o Arch/systemd dividiria CPU, memória, IO e PIDs
entre slices no rodin — nem o que acontece sob pressão de memória com
ou sem zram. É esse o eixo, ortogonal a driver/DTS: mesmo com todos os
blocos provados, política de recursos continua pergunta própria.

## O que está pinado (55 perguntas, todas `null`/`NAO-PROVADO`)

- **Controllers (6)**: `cpu, memory, io, pids, cpuset, freezer` —
  `disponivel` e `habilitado_subtree` `null`. Listar é vocabulário de
  pergunta: controller existir no kernel genérico não prova estar
  compilado, montado em hierarquia unificada v2 nem habilitado no
  `cgroup.subtree_control` do rodin.
- **Delegação systemd (6 células + 3 slices)**: `Delegate=` por slice
  (`init.scope`, `system.slice`, `user.slice`), controllers delegados,
  quem gerencia a raiz e se há processo interno na raiz (regra
  no-internal-process) — tudo `null`. Delegação alegada sem fonte é
  exatamente como um limite vira escapável pelo slice filho.
- **Limites (10)**: `memory.max/high/low/min`, `memory.swap.max`,
  `cpu.max`, `cpu.weight`, `io.max`, `io.weight`, `pids.max` —
  `valor_declarado=null` e `aplicado="NAO-ALEGADO"` pinado. Nem
  `true` (alega aplicado) nem `false` (alega não aplicado) passam:
  offline, sem ler cgroupfs nem unit, nenhum dos dois tem fonte.
  Limite declarado em unit também não provaria escrita efetiva (s2).
- **Pressão de memória vs zram (11 células `null`)**: PSI
  `some`/`full`, eventos de pressão, contagem de OOM-kill, presença/
  tamanho/algoritmo/prioridade do zram, swap total e a relação
  pressão×zram — **sem números inventados**: o checker reprova
  qualquer número fora da allowlist (placar, HW, cobertura), então
  tamanho de zram ou percentual de PSI chutado não entra nem como
  exemplo. PSI alto não prova causa nem papel do zram (s4); zram
  presente não prova swap ativo nem alívio (s5).

`null` tem legenda pinada: NAO-PROVADO + sem evidência + comportamento
não afirmado. A `cobertura` (55) é recomputada das estruturas pelo
checker; é contagem de perguntas, não de provas, e não move o placar
54/190.

## Não-transferência (s1–s6), riscos (r1–r6) e travamento

Controller disponível não prova limite aplicado (s1); delegação não
prova controller habilitado no subtree (s3); comportamento de outro
SoC/distro não transfere (s6). Riscos centrais: `memory.max` assumido
mata processo sob pressão (r1), delegação ampla escapa do limite do
pai (r2), zram dimensionado por chute troca pressão de memória por
CPU (r5). `travamento`: `flip_permitido`, `ok_explicito_deivison`,
`aplicar_limites`, `escrever_cgroupfs` e `executar_hw` pinados
`false`; `bloco_unico/acao_nomeada/data_ok` `null` — preencher é OK
forjado e reprova.

## Checker/testes e saída do BLOCKED

`cgroup9_check.py` + `cgroup9_model.py` (stdlib, módulos prefixados
`cgroup9_`), fail-closed: chaves exatas em todos os níveis, tipos
estritos (`"false"` ≠ `false`, bool ≠ int), conjuntos canônicos
ordenados, células `null` pinadas, scan de números fora da allowlist,
cobertura recomputada, chave duplicada/vazio/JSON inválido reprovam e
varredura anti-vazamento. Fixtures: 27 (1 PASS na forma BLOCKED + 26
FAIL por eixo). Testes:
`python3 -B -m unittest tests/test_swarm_w9_73_cgroup9.py -v`
(≥12, incl. scan restrito aos arquivos da lane, sem IP/caminho-home/
pycache).

Saída do BLOCKED, nesta ordem e só com OK explícito do Deivison
nomeando ação e um único bloco: fonte primária (config do kernel 7.3
do rodin + units systemd do rootfs Arch) respondendo controllers e
delegação; leitura RO de cgroupfs em hardware já validado para
limites/PSI/zram reais; só então qualquer escrita de limite, fora
deste inventário.
