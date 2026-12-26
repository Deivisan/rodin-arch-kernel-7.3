# w15-73-fanotify15 — fanotify/inotify desenho, presenca null (offline)

NAO-FLASHABLE, `NO_GO_FANOTIFY15`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo novo (sem lane
fanotify/inotify anterior na 7.3): matriz fsnotify/fanotify/inotify/
dnotify e desenho de ciclo de watcher — **presenca null, nenhum
watcher alegado** (config, watchers, marks, grupo, instancia, fd e
limites sysctl todos `null`; permissao sincrona e desenho so do
fanotify, nunca do inotify).

- `fanotify15_modelo.py` — constantes e `pode_criar_watcher` fail-closed.
- `fanotify15_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho-watcher.json`, `limites.json`,
  `proibicoes.json` — documentos validados em conjunto.
- `fixtures/` — mutacoes adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-fanotify15/fanotify15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_fanotify15.py -v
```
