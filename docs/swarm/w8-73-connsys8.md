# w8-73-connsys8 — grafo WMT/STP/funcoes + coexistencia (Linux 7.3, rodin/MT6899)

**NAO-FLASHABLE, HW=0, authorizes=false.** Lane offline, so papel:
nada aqui abre dispositivo, liga o CONSYS, carrega firmware, transmite,
faz flash/reboot ou escreve em UFS. Sem push a partir desta staging;
integracao e decisao do orquestrador. **NVRAM sagrada** (e nvdata/nvcfg/
protect1/2/sec1/proinfo/frp/persist): identidade/calibracao de radio
nunca entra no plano, nem como chave aninhada.

## Eixo novo vs connsys anterior

`w1-73-connsys` julga *operacoes de inspecao* (stat/hash duplo/probe em
nos `/dev/stp*`, firmware combo e particoes sagradas). Esta lane nao
repete isso: julga a **consistencia de um plano declarativo** do
subsistema — grafo de dependencias entre nucleo WMT, transporte STP e
funcoes Wi-Fi/BT/GPS/FM, unicidade de canal logico por funcao e
declaracao de coexistencia quando Wi-Fi e BT coexistem no plano.
Sao regras de auditoria do papel, **nao** prova de sequencia de
bring-up em hardware: HW=0, nada foi validado no aparelho.

## O que o checker aceita (allowlist, fail-closed)

Manifesto `w8-73-connsys8/v1`, `kernel=7.3`, `device=rodin`,
`soc=mt6899`, `flashable/authorizes/authorizes_flash/authorizes_write
=false` (bool exato — `0`/`"false"` nao contam), `synthetic=true` e
`stages` nao-vazias onde:

- funcoes sao so `wmt_core` (rank 0) → `stp_transport` (rank 1) →
  `wifi`/`bt`/`gps`/`fm` (rank 2); `wmt_core` e `stp_transport` sao
  obrigatorias e ao menos uma funcao de radio deve existir;
- cada funcao aparece no maximo uma vez, com seu canal logico unico
  (`ctrl`/`transport`/`wifi`/`bt`/`gps`/`fm`) e id bem-formado;
- `depends_on` so aponta para ids existentes, sem auto-laco/duplicado
  e sempre para rank estritamente menor (grafo aciclico por construcao),
  cobrindo a dependencia exigida (`stp_transport`→`wmt_core`,
  radio→`stp_transport`); `wmt_core` nao depende de nada;
- acao de estagio e so declarativa: `declare_only`,
  `inspect_metadata`, `record_state`;
- coexistencia coerente: Wi-Fi+BT juntos exigem
  `coexistence_mode=declared_arbitration`; sem o par, so
  `not_applicable` — mismatch nos dois sentidos e FAIL.

Todo o resto falha: `power_on/off`, `firmware_load`, `wmt_command`,
`stp_send`, `rf_test`, `transmit`, `set_mac`, `efuse_write`,
`nvram_write`, `ioctl`, `flash`..., funcao/canal desconhecido ou
duplicado, dependencia desconhecida/ciclica/mesmo-rank, chave
desconhecida e qualquer chave de conteudo/identidade/NVRAM/RF
(`mac_address`, `bd_address`, `calibration`, `nvram`, `tx_power`,
`content`...) em qualquer profundidade.

## Arquivos

- `lab/swarm/w8-73-connsys8/connsys8_matrix.py` — funcoes/ranks/canais.
- `lab/swarm/w8-73-connsys8/connsys8_checker.py` — checker + CLI
  (0 PASS, 1 FAIL, 2 entrada ilegivel, tambem fail-closed).
- `lab/swarm/w8-73-connsys8/fixtures/` — 29 fixtures (3 pass, 26 fail).
- `tests/test_swarm_w8_73_connsys8.py` — veredito das fixtures, CLI e
  fail-closed de tipos/ausencias/profundidade/coexistencia.

## Limites

Passar no checker **nao autoriza** executar o plano no aparelho nem
prova ordem real de bring-up; so diz que o plano e internamente
consistente e somente-declarativo. Ligar o CONSYS, carregar firmware,
qualquer escrita e qualquer flash seguem exigindo OK explicito do
Deivison.
