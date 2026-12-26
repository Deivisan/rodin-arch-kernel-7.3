# w11-73-devlink11 — device links supplier/consumer e ordem de probe (rodin MT6899, kernel 7.3)

**NAO-FLASHABLE, HW=0, `enableable=false`, `authorizes=false`,
`plan_current=[]`.** Sem flash, reboot, fastboot, escrita em UFS/GPT ou
`status="okay"` novo. As lanes w1–w6-73-dt* congelaram matriz, fecho,
sensibilidade, combinatória, completamentos e integridade da
transcrição. Eixo novo desta lane: o **desenho de device links**
(supplier/consumer) sobre as 5 arestas conhecidas da w2 — qual classe
de link é segura hoje, qual envenena o probe e qual finge ordenar sem
ordenar. Desenho não é medição: `is_hw_evidence=false`.

## Semântica modelada

- **Managed**: o probe do consumer só roda depois do supplier bound.
  Supplier que nunca binda (`disabled`, sem driver) ⇒ consumer
  habilitado fica **deferred permanente** — não é falha de probe, é
  probe que nunca acontece, silencioso na lista de deferred.
- **Stateless**: só ordenação de PM/suspend; **zero gate de probe**.
  Não substitui ordem de probe.
- **Sem link** (purge tipo fw_devlink de supplier `disabled`): também
  zero gate — o consumer pode probar sem clock/phy/power. Purge não é
  prova de independência (eco da w5: desconhecido ≠ independente).
- **PM_RUNTIME/RPM_ACTIVE**: exigem supplier com driver e runtime PM
  provados. Com HW=0, **0 links** podem carregar essas flags.

## Resultado: 1 realizável, 4 envenenados

| link consumer→supplier | supplier | managed hoje |
|---|---|---|
| `uart0→clk26m` | implícito, bindable (w1 `pode_okay=P`) | **realizável** |
| `ufshci→ufsphy` | `disabled` | envenenado |
| `ufshci→topckgen` | `disabled` | envenenado |
| `ufshci→ufscfg_ao` | `disabled` | envenenado |
| `ufshci→ufscfg_pdn` | `disabled` | envenenado |

O único desenho seguro para os 4 do UFS é managed **só depois** de
cada supplier virar bindable (driver+binding+status, lane própria).
Habilitar `ufshci` antes disso, com link managed, troca bloqueio
visível (52 bloqueios da w2) por deferred permanente invisível; sem
link ou stateless, troca por probe sem provider. As três saídas
"rápidas" são recusadas pelo checker.

## Ordem de probe conhecida é quase nenhuma ordem

Poset das 5 arestas sobre 22 nós: cadeia mais longa = 2, fan-out de
cada supplier = 1, cascata máxima de unbind managed = 2 nós
(supplier+consumer). Extensões lineares = 22!/10 =
112400072777760768000 — ou seja, a ordem conhecida restringe só um
fator 10 das permutações; declarar "ordem de probe definida" a partir
disso é inferência proibida. E isso é só o grafo conhecido: das 100
arestas potenciais desconhecidas da w5, 12 apontariam para `clk26m`
(bindable) e **88 para supplier `disabled`** — criar managed link
cego sobre aresta potencial tem 88 alvos envenenados possíveis no
espaço de completamentos, antes de qualquer evidência nova.

## Inferências proibidas (12, todas fechadas)

Managed p/ supplier disabled é seguro, stateless substitui gate de
probe, sem link consumer proba seguro, purge fw_devlink prova
independência, deferred permanente é falha de probe, habilitar
consumer antes do supplier ok, PM_RUNTIME sem driver supplier ok,
AUTOPROBE_CONSUMER garante probe, ordem topológica conhecida é a
ordem real, link realizável do uart prova HW, cascata de unbind
medida em HW e desenho de links autoriza enable.

## Checker fail-closed

Módulos únicos prefixados: `devlink11_facts.py` (fatos w1/w2/w5),
`devlink11_model.py` (classificação managed/stateless/sem-link/PM,
poset e potenciais), `devlink11_validate.py` (recomputação, chaves
exatas, tipos estritos — bool≠int, `"false"`≠`false` — e travas
semânticas: supplier `disabled` ⇒ envenenado, PM_RUNTIME sempre
fechado, 1 realizável/4 envenenados) e `devlink11_checker.py` (CLI).
`design.json` é o derivado congelado. **36 fixtures negativas (≥12)**,
todas recusadas; rc 0 ok / 1 recusado / 2 uso-IO.

```sh
python3 lab/swarm/w11-73-devlink11/devlink11_checker.py \
  lab/swarm/w11-73-devlink11/design.json \
  --fixtures lab/swarm/w11-73-devlink11/fixtures.json
python3 -m unittest tests.test_swarm_w11_73_devlink11  # da raiz da tree
```

## Gates abertos (não autorizam nada)

Binding mt6899 upstream, driver de clock mt6899, driver pinctrl,
driver scpsys, drivers supplier do UFS, deps desconhecidas fechadas,
runtime PM provado, prova HW 7.3 e OK explícito do Deivison para
flash — todos `false`. Fechar um gate exige lane própria com
evidência; esta lane só impede desenhar link que envenena, finge
ordenar ou autoriza enable sem supplier bindable.

Owns: `lab/swarm/w11-73-devlink11/**`, `docs/swarm/w11-73-devlink11.md`,
`tests/test_swarm_w11_73_devlink11.py`. Repo alvo
`Deivisan/rodin-arch-kernel-7.3`, NAO-FLASHABLE. Sem push/API nesta
lane (staging local).
