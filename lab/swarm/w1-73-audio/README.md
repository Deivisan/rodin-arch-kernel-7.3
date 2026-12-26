# w1-73-audio — inventário de superfícies de áudio 7.3 (HW0, NAO-FLASHABLE)

Áudio **sem DL0**: DL0/FS19xx/playback/captura/mixer-write proibidos nesta
lane. Só auditoria offline (matriz superfície × risco × método × gate ×
evidência); nenhuma abertura de PCM, escrita de mixer, flash, reboot ou UFS.

- `matriz.json` — 10 superfícies (DL0, FS19xx, DL1, UL2, ADDA mux/DMIC,
  mt6368/accdet, vaud18, BT-CVSD, USB, hipótese mt6375), todas com
  `acoes_permitidas=[]`. Evidência base é do snapshot 6.6 auditado e
  **não transfere prova p/ 7.3**.
- `check_audio.py <plano.json>` — checker fail-closed, tipos estritos
  (`0`/`"false"` ≠ `False`), chaves exatas, estado/risco presos à matriz,
  varredura anti-contrabando de comandos de execução. Teto:
  `AUDITORIA_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/` — 1 pass + 21 fails de 1 defeito.
- `run.sh` — pass tem que passar; toda fixture fail tem que bloquear.

Doc: `docs/swarm/w1-73-audio.md`. Testes: `tests/test_swarm_w1_73_audio.py`.
