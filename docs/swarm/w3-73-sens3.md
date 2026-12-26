# w3-73-sens3 — contrato offline de sensores 7.3 (rodin/mt6899)

**NAO-FLASHABLE, HW=0.** Zero flash/reboot/UFS/DL0/escrita no rodin,
zero push nesta lane. Owns: `lab/swarm/w3-73-sens3/**`, este doc e
`tests/test_swarm_w3_73_sens3.py`. Nao toca o #44.

Nota de staging: ja existe uma lane sens3 anterior (PR #133, citada
pela sens5) em `w3-73-sens3-staging/` sem `tree/`; esta entrega
materializa o contrato no caminho pedido `73-w3-sens3-staging/tree/`
com checker mais estrito e nome de teste com underscores. Nao e
evidencia nova de hardware nem substitui o PR #133 sem decisao do
orquestrador.

## O que o contrato trava (fail-closed)

| Bloco | Travado | Continua nao provado |
|---|---|---|
| accel | 24 candidatos de mount (permutacao com sinal, det=+1; reflexao det=-1 fora), `mount_selected=null`, mapa de orientacao como hipotese (`normal=+Y`, `bottom-up=-Y`, `left-up=+X`, `right-up=-X`, `flat=undefined`), norma ~9,81 m/s2, tolerancias <=1,5 m/s2 e <=15 graus | sinal/mount reais: exige 2 poses HW nao-colineares |
| ALS | so `in_illuminance_input`, thresholds e sample rate `null` | limiares/rate reais em HW |
| mag | `unit=null`, `scale=null`, `heading_formula=null` com os 2 candidatos `atan2(y,x)`/`atan2(x,y)` abertos | unidade e heading: rotacao 360 em HW |
| proximity | so `in_proximity_raw`, chip `unknown`, `scale/distance=null`, histerese sintetica 500<800 declarada sintetica | chip, scale e limiares medidos |
| proxy | claim obrigatorio, nada entrega sem claim ou suspenso, resume so restaura claimed, release sem claim = erro | comportamento real do proxy no rodin |
| timestamps | monotonicidade exigida, `clock_source=null` | fonte de clock real do SCP/IIO |

Gates (todos `blocked`, `evidence=null`): `accel-pose-1`,
`accel-pose-2-noncollinear`, `als-cover-uncover-hw`,
`mag-rotation-360-and-unit`, `proximity-near-far-measured`,
`proxy-claim-suspend-resume-hw`. Nenhum gate desbloqueia a partir de
fixture sintetica: selecionar mount, declarar unidade, distancia,
calibracao, sample rate ou `okay` faz o checker falhar.

## Entregue

- `lab/swarm/w3-73-sens3/contract.json` — contrato maquina-legivel.
- `lab/swarm/w3-73-sens3/sens3_check.py` — checker stdlib fail-closed
  (chaves exatas, tipos sem bool-como-numero, varredura recursiva de
  `flashable/hw_evidence/authorizes/actions_now`, contagem dos 24
  candidatos recalculada, JSON ilegivel = FAIL).
- `lab/swarm/w3-73-sens3/fixtures/fail-*.json` — exemplos negativos.
- `tests/test_swarm_w3_73_sens3.py` — 30 testes (contrato limpo +
  28 mutacoes fail-closed + contagem de candidatos).

Rodar da raiz da tree: `python3 lab/swarm/w3-73-sens3/sens3_check.py`
e `python3 -m unittest discover -s tests -p 'test_swarm_w3_73_sens3.py'`.
