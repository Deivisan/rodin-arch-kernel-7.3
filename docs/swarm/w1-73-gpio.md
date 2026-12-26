# w1-73-gpio — GPIO: contrato linha × consumidor (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false**. Owns só `lab/swarm/w1-73-gpio/`,
este doc e `tests/test_swarm_w1_73_gpio.py`. Sem push nesta lane.

## Ângulo

`w1-73-pinctrl` cobre estados × config elétrica e `w4-73-gpio` cobre
banks iocfg/EINT/flip. Esta cobre a camada entre as duas: o **contrato
linha↔consumidor** estilo gpiod — direção, `initial`, bias/drive,
polaridade, hog, exclusividade de consumidor, flags do consumidor e
trigger/wakeup. Erro aqui (dois consumidores na mesma linha, flag
`active-low` contra a linha, wakeup sem trigger, `initial` em entrada)
compila e só aparece como IRQ morta ou rail no nível errado em bring-up.

## Regras (fail-closed)

- Envelope: `lane`/`kernel` exatos, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` (inteiro, não `bool`), sem chave
  ausente nem desconhecida em nenhum nível, `ngpio` em [1,1024].
- Linhas: lista não-vazia, `offset` único em [0,ngpio) e fora de
  `reserved_offsets` (também únicos e em faixa), nome slug único global
  (linhas + consumidores), `direction` ∈ {in,out}, `bias` ∈
  {none,pull-up,pull-down,disable}, `drive` ∈
  {push-pull,open-drain,open-source}, `active_low`/`hog` bool estrito.
- `initial`: saída exige inteiro 0/1 (`bool` reprova); entrada exige
  `null`. `open-drain`/`open-source` exigem `direction=out`.
- Consumidores: `line` referencia linha definida, **um consumidor por
  linha**, linha `hog` não aceita consumidor, `wakeup` bool.
- Flags ⊆ {input,output,active-low,open-drain,open-source,
  bias-pull-up,bias-pull-down,bias-disable}, sem duplicar nem
  conflitar entre si, e **nunca contradizendo a linha** (direção,
  polaridade, drive, bias). Omissão é permitida; contradição, não.
- Trigger ∈ {none,rising,falling,both,level-high,level-low}; saída só
  aceita `none`; `wakeup=true` exige trigger ≠ `none`.
- Tipos estritos: `bool`≠`int`, `"false"`≠`false`. Vazio/não-objeto
  reprova.

## Limites honestos

Descritor e fixtures são **sintéticos**: `ngpio=32`, offsets, nomes,
bias e triggers não são fato do MT6899/rodin. Antes de virar DTS/gpiod
real, extrair linhas/consumidores do DTS/headers vendor (fonte
primária) e reconciliar com os ocupados já registrados nas lanes de
pinctrl. Checker verde ≠ hardware validado; segue NAO-FLASHABLE até
prova em hardware com OK explícito do Deivison. Zero
flash/reboot/UFS/GPT/DL0.

## Verificação

26 fixtures (3 pass, 23 fail — uma violação por arquivo) +
`tests/test_swarm_w1_73_gpio.py` (fixtures, mutações
bool-int/string/vazio e rc da CLI: pass=0, fail=1, arquivo ausente≠0).
