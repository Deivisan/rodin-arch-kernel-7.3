# w1-73-opp — OPP/cpufreq MT6899 (7.3, offline HW0, NAO-FLASHABLE)

Owns: `lab/swarm/w1-73-opp/**`, `docs/swarm/w1-73-opp.md`,
`tests/test_swarm_w1_73_opp.py`. Zero HW/flash/reboot/UFS/merge/delete/
force. `executar=false`, `authorizes=false` invariantes.

- `matriz.json` — policy/node/bloqueio × gate × evidência,
  `acoes_permitidas=[]` em toda célula.
- `plano.json` — estado preservado canônico (HH32): endpoints medidos
  no 6.6.166-v2, DTS disabled, sem OPP intermediário/microvolt.
- `check_w1_73_opp.py` — checker fail-closed; teto
  `DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO`, senão
  `BLOQUEADO_OPP_CPUFREQ_FAIL_CLOSED` + bloqueadores nomeados.
  CLI: rc 0 pass / 2 bloqueado / 3 leitura-JSON (fail-closed).
- `fixtures/` — 1 pass + 14 fails de 1 defeito; `run.sh` confere todos.

Proibido nesta lane: enable, inventar OPP intermediário ou
`opp-microvolt`, stub de `cpu-supply` sem decisão do Deivison, flash.
Próximo passo real (fora da lane): coleta HW read-only de
`scaling_available_frequencies` por policy + cpu-supply MT6319.
