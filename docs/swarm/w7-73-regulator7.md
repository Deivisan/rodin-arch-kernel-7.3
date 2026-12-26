# w7-73-regulator7 — estados de suspensao/retomada de rails (7.3, HW=0, NAO-FLASHABLE)

**NAO-FLASHABLE. HW=0. Gate real aberto. `authorizes=false`,
`energizes=false`. Nao autoriza flash, reboot, escrita em UFS,
energizar rail nem qualquer acesso a hardware (rodin/MT6899).**

Owns: `lab/swarm/w7-73-regulator7/**`, `docs/swarm/w7-73-regulator7.md`,
`tests/test_swarm_w7_73_regulator7.py`. Sem push nesta lane.

## Eixo novo vs regulator anteriores

Lidos `docs/swarm/*regulator*` do repo 7.3 (w1-73-regulator) e as lanes
reg/reg2..reg9 em staging. Cobertos antes: seletores/dropout/settle/
modo/carga (w1), MT6375 otg-vbus (reg/reg2), identidade cross-chip
MT6368/MT6375/MT6319 (reg3), power-up/inrush/boot-on (reg4), always-on
absoluto (reg5), fecho transitivo de supply (reg6) e matriz
consumidor x rail x depth x split (reg7/reg8/reg9). Nenhuma tratava a
**maquina de estados de suspensao**: o que cada rail faz em suspend
(on/off/standby), retencao minima, wakeup, pai dormindo com filho
acordado, ordem de suspensao inversa a de retomada e restauracao
exata do estado normal no resume. E esse o objeto aqui, sobre modelo
declarado/sintetico (nao e captura de DTS/PMIC; valores nao vao p/ DTS).

## MT6319: faixa nao e valor por OPP

A faixa conhecida do MT6319 e apenas faixa. Rail `mt6319` reprova se
declarar uv concreto (normal/suspend/resume), mapa por-OPP (qualquer
chave/valor `opp`) ou `voltage_source` diferente de
`range_only_unproven`; consumidor ativo em suspensao sobre mt6319
tambem reprova (uv nao provado). Sem captura real, nao ha tensao
concreta a declarar — fail-closed.

## Regras verificadas

- Schema estrito: chaves exatas, bool nao e int, ids unicos e disjuntos
  entre rails/consumidores, parents conhecidos e aciclicos, literais
  proibidos (endereco IP, caminho pessoal) reprovam.
- Claims travadas: `nao_flashable=true`, `hw_percent=0`,
  `authorizes=false`, `gate_real_closed=false`, `energizes=false`.
- Modo x tensao: `off` sem uv/reason e nunca wakeup-critical; `on`/
  `standby` com uv dentro da constraint; `standby` exige
  `retention_min_uv <= suspend_uv <= normal_uv` e reason de retencao;
  `on` em suspensao exige wakeup-critical ou reason (senao injustificado).
- Pai/filho em suspensao: ancestral `off` com descendente `on`/
  `standby` reprova; resume do filho antes do pai reprova.
- Ordens: `suspend_order` e `resume_order` permutacoes 1..N e
  inversas entre si (`suspend + resume = N+1` por rail).
- Resume restaura exatamente `normal_uv`.
- Consumidores: ativo em suspensao exige rail nao-off e uv de
  suspensao dentro da faixa declarada; wakeup-source inativo reprova;
  inativo com faixa declarada reprova.

Veredito de sucesso e apenas `OFFLINE_PASS_GATE_OPEN`: prova o modelo
offline, nada sobre hardware.

## Arquivos

- `lab/swarm/w7-73-regulator7/regulator7_checker.py` — checker (stdlib)
- `lab/swarm/w7-73-regulator7/fixtures/*.json` — 3 pass + 22 fail
- `lab/swarm/w7-73-regulator7/README.md`, `run.sh`
- `tests/test_swarm_w7_73_regulator7.py` — unittest

## Bloqueadores para qualquer promocao

`real_pmic_capture`, `hw_suspend_resume_rollback`,
`deivison_explicit_ok` — nenhum fechado por esta lane.
