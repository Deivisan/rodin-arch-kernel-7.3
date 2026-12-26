# w1-73-dt — matriz DT mt6899 (rodin, kernel 7.3)

**NAO-FLASHABLE, HW=0.** Congela a matriz nó × dimensão de evidência
(22 nós × 8 dimensões = 176 células: 48P/66U/41X/21N) derivada só dos
fatos transcritos de `mt6899-rodin-stage3.dts` (RFC stage3, não testado
em hardware). Não escreve DTS novo, não habilita nó, não autoriza
flash/reboot/UFS: `enableable=false`, `authorizes=false`,
`plan_current=[]`, gates todos fechados.

- `checker.py` — fatos + regras de derivação + validação fail-closed
  (recomputa matriz, contagens, overlaps de `reg`, duplicados de IRQ e
  blockers de enable; qualquer divergência recusa). rc 0/1/2.
- `design.json` — matriz e contagens derivadas (gerado de
  `checker.expected_design()`).
- `fixtures.json` — 34 fixtures negativas (≥12), todas recusadas.

Uso:

```sh
python3 checker.py design.json --fixtures fixtures.json
python3 -m pytest ../../../tests/test_swarm_w1_73_dt.py  # ou unittest
```

Células: P=provado/medido, U=aberto/desconhecido, X=bloqueado/ausente,
N=não-aplicável. Coluna `prova_hw_73` tem P=0 por construção: matriz
não é prova de hardware. Detalhe em `docs/swarm/w1-73-dt.md`.
