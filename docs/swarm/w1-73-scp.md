# w1-73-scp — SCP: firmware, cores, canais IPI e ciclo de vida (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false**. Owns só `lab/swarm/w1-73-scp/`,
este doc e `tests/test_swarm_w1_73_scp.py`. Sem push nesta lane.

## Ângulo

O SCP (System Control Processor) é um coprocessador com firmware próprio:
antes de qualquer DTS/driver, o desenho precisa ser internamente
consistente — firmware cabe na região reservada e tem hash, canais
IPI/mailbox apontam para core e memória compartilhada reais, e o ciclo
de vida (load → start → open → send → close → stop → unload) não pode
bootar core sem firmware, enviar IPI em canal fechado nem terminar com
core/canal pendurado. Esta lane é esse checker offline, fail-closed.

## Regras (fail-closed)

- Envelope: `lane`/`kernel` exatos, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` (inteiro, não `bool`), sem chave
  ausente nem desconhecida em nenhum nível.
- Cores: ≥1, nome e id únicos. Nomes globalmente únicos entre cores,
  regiões e canais.
- Regiões: `kind` em {firmware, shared, log}, base/size alinhados a 4K,
  size>0, sem overlap; exige ≥1 firmware e ≥1 shared.
- Firmware: `load_authorized=false` sempre (bool). Presente ⇒ size>0,
  size ≤ capacidade total das regiões firmware, `sha256` de 64 hex
  minúsculos, nome basename sem path. Ausente ⇒ size=0, `sha256=null` e
  `sequence` vazia.
- Canais IPI: id único, core existente, região existente e
  obrigatoriamente `shared`, `direction` em {ap_to_scp, scp_to_ap,
  bidirectional}, `max_payload` múltiplo de 4 e ≤ tamanho da região,
  IRQ de fault única e >0.
- Sequência: máquina de estados — load antes de start, start antes de
  open, open antes de send, close antes de stop, stop antes de unload;
  sem duplicar load/start/open; ação fora da lista (ex.: `flash`)
  reprova; fim obrigatoriamente limpo (nada carregado/rodando/aberto).
  Sequência vazia com firmware presente é desenho parado válido.
- Tipos estritos em tudo: `bool`≠`int`, `"false"`≠`false`, string
  numérica reprova, entrada malformada (inclusive não-hashable) reprova
  sem levantar exceção.

## Limites honestos

Descritor e fixtures são **sintéticos**: nenhum id, endereço, IRQ, nome
de firmware ou limite aqui é fato do MT6899/rodin. Antes de usar em DTS
real, extrair cores/regiões/canais/IRQs do DTS/headers vendor (fonte
primária) e só então alimentar o checker. Checker verde ≠ hardware
validado; continua NAO-FLASHABLE até prova em hardware com OK explícito
do Deivison. Nada aqui autoriza carregar firmware, bootar o SCP, flash,
reboot ou escrita em UFS.

## Verificação

26 fixtures (3 pass, 23 fail — violação-alvo por arquivo) +
`tests/test_swarm_w1_73_scp.py` (fixtures, mutações bool-int/string/
malformado, ciclo de vida e rc da CLI: pass=0, fail=1, ausente≠0) +
`lab/swarm/w1-73-scp/run.sh` varrendo as fixtures.
