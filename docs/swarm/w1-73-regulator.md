# w1-73-regulator — modelo offline de rails PMIC (Linux 7.3 / mt6899 rodin)

**NAO-FLASHABLE. HW=0%. Gate real aberto. Nao autoriza flip, flash,
reboot, escrita em UFS nem qualquer acesso a hardware.**

Checker offline e fail-closed de um modelo declarado/sintetico de
regulators: supplies (vin ou rail pai), tabela de seletores de tensao,
constraint min/max, dropout vs supply, passo maximo de rampa,
settle/enable-delay com `poll_settle`, modo `normal`/`low_power` e
consumidores com faixa de tensao e carga (mA). Nao e captura de DTS,
de PMIC real (MT6363/MT6315 ou outro) nem de registradores do rodin;
valores das fixtures sao sinteticos e nao devem ser copiados para DTS.

## Arquivos (owns desta lane)

- `lab/swarm/w1-73-regulator/regulator.py` — checker (stdlib only)
- `lab/swarm/w1-73-regulator/fixtures/*.json` — 3 pass + 24 fail
  (1 defeito = 1 erro, sem cascata)
- `lab/swarm/w1-73-regulator/README.md`, `run.sh`
- `docs/swarm/w1-73-regulator.md` — este documento
- `tests/test_swarm_w1_73_regulator.py` — unittest

## Regras verificadas

- Schema estrito: chaves exatas em todos os niveis, bool nao e int,
  ids unicos entre supplies/rails/consumidores, grafo de supplies
  aciclico, layout de cfg (vsel/enable/mode) sem sobreposicao em 32 bits
  e largo o bastante para codificar todos os seletores.
- Claims travadas: `nao_flashable=true`, `hw_percent=0`,
  `gate_real_closed=false`, `authorizes_flip=false`; QEMU apenas
  declarado, nunca executado (timeout 1..60 s).
- Ancora opcional `expect_head` (sha256 canonico do documento);
  mismatch reprova antes de simular. Sem ancora, `external_anchor`
  permanece nos `blocking_criteria`.
- Sequencia: tempo monotonico; op reprovada nao e aplicada.
  `enable` exige supply on e headroom de dropout, e abre janela de
  settle (`enable_delay_us`); `set_voltage` com rail on abre janela de
  `settle_us`. Qualquer op no rail (ou `consumer_start`) antes do
  `poll_settle` reprova; poll cedo ou sem pendencia reprova.
- `set_voltage`: tensao tem de estar na tabela de seletores, dentro da
  constraint, diferente da atual, passo <= `max_step_uv`,
  `uv + dropout <= supply` e sem quebrar faixa de consumidor ativo.
- `disable`: proibido com consumidor ativo, com rail filho on ou em
  rail critico (always-on).
- `consumer_start`: rail on e settled, tensao na faixa do consumidor,
  soma de cargas <= `max_load_ma`.
- `set_mode low_power`: proibido com consumidor ativo; noop proibido.
- Fechamento: sem settle pendente, `final_cfg_words` exatas e estado
  quiescente (consumidores parados, nao-criticos off, criticos on,
  modos em `normal`). `initial_cfg_words` tambem sao conferidas.

Veredito de sucesso e apenas `OFFLINE_PASS_GATE_OPEN`: prova o modelo
offline, nada sobre hardware.

## Bloqueadores para qualquer promocao

`external_anchor`, `real_pmic_capture`, `hw_boot_one_rail_rollback`,
`deivison_explicit_ok` — nenhum fechado por esta lane. Promocao exige
captura real de PMIC/DTS, validacao em hardware com rollback de um
rail e OK explicito do Deivison.

## Rodar

```sh
lab/swarm/w1-73-regulator/run.sh
python3 -m unittest tests.test_swarm_w1_73_regulator -v
python3 lab/swarm/w1-73-regulator/regulator.py \
  lab/swarm/w1-73-regulator/fixtures/pass.json --json
```
