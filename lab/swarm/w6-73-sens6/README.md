# w6-73-sens6 — config sensor×knob (7.3, NAO-FLASHABLE, HW=0)

Matriz 6 sensores × 8 knobs de configuração (faixa/ODR/FIFO/
watermark/interrupt/wakeup/power/self-test), tudo `selected=null`,
`authorizes=false`. Ver `docs/swarm/w6-73-sens6.md`.

Rodar da raiz da tree:
`python3 lab/swarm/w6-73-sens6/sens6_check.py` e
`python3 -m unittest discover -s tests -p 'test_swarm_w6_73_sens6.py'`.
