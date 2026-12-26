# w1-73-mmc — MMC/SD 7.3 fundacao (offline, NAO-FLASHABLE)

NO_GO_MMC, authorizes_flash/probe/write=false, prova_hw=0.
Docs: matriz-gate-evidencia.json (12 gates x 5 evidencias = 60 celulas),
inventario-hosts.json (4 hosts, existe=null), parametros-desconhecidos.json
(14 parametros, todos valor=null). Checker multi-doc fail-closed +
24 fixtures adversariais. UFS/GPT/DL0 intocados, fora de escopo.

```bash
python3 -B lab/swarm/w1-73-mmc/check_mmc.py
python3 -B -m unittest tests/test_swarm_w1_73_mmc.py -v
```
