# backlog2309-02 — modem CCCI/CCIF: ordem de carga fail-closed

**NAO-FLASHABLE, HW=0, authorizes=false.** Desenho sintético offline
em staging, sem push/flash: nada carrega módulo, faz probe/bind,
reseta o modem, vota power, lê NVRAM ou escreve em UFS. Passar no
checker não autoriza carga alguma; passo real exige OK do Deivison.
Nota: AGENTS.md do repo pausa lanes de papel — isto fica como
guarda/especificação em staging até o orquestrador decidir.

## Eixo (novo vs w12 UNBOUND)

A w12 fixa CCIF unbound/HS1 nunca alegado. Esta lane fixa a **ordem
de carga como desenho**, com **modem 0-primário**: nenhuma entrada
CCCI/CCIF com `primary=true`, nenhuma na posição 0 (posição 0 é
`reserved_primary` placeholder), `load=never` nas duas.

- Ordem única: `reserved_primary` → `prerequisite_placeholder` →
  `ccci_core` → `ccif_transport`; dependência estritamente anterior,
  CCIF antes de CCCI ou pular dependência = FAIL.
- Gate fail-closed: dependência faltante ou violação de ordem =
  `abort_all`/`halt_and_report`, `partial_load_allowed=false`,
  `auto_retry=false`, `max_attempts=0`, fallback só reportar/escalar.
- Placeholders abstratos: nenhum nome afirma driver, DT ou
  dependência real do MT6899 — política interna, não prova de HW.
- Tipos exatos (`hw=0` int, `false` bool; `"false"`/`0` não contam),
  chave desconhecida/ausente, chave de identidade ou alegação
  (`hs1`, `probe_ok`, `bound`...) em qualquer campo = FAIL.
  CLI: 0 PASS, 1 FAIL, 2 ilegível/ausente.

## Arquivos

- `lab/swarm/backlog2309-02-modem/modem_load_matrix.py`
- `lab/swarm/backlog2309-02-modem/modem_load_checker.py`
- `lab/swarm/backlog2309-02-modem/fixtures/` (2 pass, 14 fail)
- `tests/test_backlog2309_02_modem_load.py`
