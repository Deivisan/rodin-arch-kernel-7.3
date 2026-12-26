# w1-73-import — inventário/importação dos staging 7.3 (HW0, NAO-FLASHABLE)

Só inventário offline: **nada é copiado p/ repo, sem push/merge/flash/
reboot/UFS**. Importar exige revisão + OK explícito em lane separada.

- `inventario.json` — snapshot 2026-12-26T00:43:12-03:00 de todos os
  `73-w1-*-staging/tree/` (sem esta lane, sem `__pycache__`/`*.pyc`):
  **1.103 arquivos, 49 lanes** (38 prontas lab+docs+tests, 9 incompletas,
  2 vazias), 0 colisões de destino, path/bytes/sha256 por arquivo.
  **277 era a contagem no dispatch** — lanes paralelas seguiram escrevendo;
  o número válido é o do snapshot, e divergência com o disco manda
  re-inventariar, nunca importar por cima.
- `check_import.py <plano.json>` — checker fail-closed, tipos estritos
  (`0`/`"false"` ≠ `False`), chaves exatas, totais/estado/contagem por lane
  presos ao snapshot (plano com total 277 bloqueia), integridade e colisão
  de destino do inventário, varredura anti-contrabando de comandos.
  Teto: `INVENTARIO_OFFLINE_COMPLETO_PEDIR_REVISAO_IMPORT_PROIBIDO`.
- `fixtures/` — 1 pass + 22 fails de 1 defeito.
- `run.sh` — pass tem que passar; toda fixture fail tem que bloquear.

Doc: `docs/swarm/w1-73-import.md`. Testes: `tests/test_swarm_w1_73_import.py`.
