# w7-73-gpio7 — trace temporal da INT do touch (GPIO9)

NAO-FLASHABLE, HW=0, `authorizes=false`. Checker fail-closed do eixo
temporal (amostras de nível × mask/ack/unmask × veredito recalculado)
para a premissa "GPIO9 INT presa em low no 6.6". Sem toggle/reset/
drive de GPIO; descritor sintético, sem fato de hardware do 7.3.

- `gpio7_model.py` — classificação determinística
  (stuck-low/idle-high/pulsing/indeterminate).
- `gpio7_check.py` — validação completa + CLI
  (`python3 gpio7_check.py fixtures/pass-stuck-low-mascarada.json`).
- `fixtures/` — 5 pass, 35 fail (uma violação por arquivo).

Detalhe e limites: `docs/swarm/w7-73-gpio7.md`.
