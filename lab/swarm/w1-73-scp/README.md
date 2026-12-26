# w1-73-scp — checker SCP (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false, flashable=false**. Sem push nesta lane.

`check_scp.py <descritor.json>` valida, fail-closed, a consistência
interna de um descritor SCP sintético: cores (nome/id únicos), regiões
firmware/shared/log alinhadas a 4K e sem overlap, firmware (presente ⇒
hash sha256 + size cabendo na região; `load_authorized=false` sempre),
canais IPI (core e região shared existentes, payload múltiplo de 4
cabendo na região, IRQ única) e a sequência de ciclo de vida
load→start→open→send→close→stop→unload como máquina de estados com
teardown limpo. Tipos estritos: `bool` não passa por `int`, `"false"`
não passa por `false`, chave ausente/desconhecida reprova, entrada
malformada reprova sem exceção.

Isto **não** afirma fatos do MT6899/rodin (ids, endereços, IRQs e
firmware reais exigem DTS/headers vendor como fonte primária) e não
autoriza carregar firmware, bootar o SCP, flash, reboot, escrita em UFS
nem merge.

Fixtures: 26 (3 `pass-*`, 23 `fail-*`). Testes:
`tests/test_swarm_w1_73_scp.py`. Varredura rápida: `./run.sh`.
Doc: `docs/swarm/w1-73-scp.md`.
