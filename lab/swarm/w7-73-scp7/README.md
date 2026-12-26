# w7-73-scp7 — ausência/degradação do SCP

Checker offline fail-closed (`scp7_absence_check.py`) do contrato de
consumidores quando o SCP está ausente ou sem resposta: boot do AP não
bloqueia, sensorhub degrada limpo, nada de dado fabricado/zero-válido,
stale só sinalizado e limitado, retry/reprobe com teto e orçamento de
espera somado. `contract.json` é o exemplo válido; `fixtures/` traz
3 pass + 34 fail (violação-alvo por arquivo). `./run.sh` varre tudo.

NAO-FLASHABLE, HW=0, `authorizes=false`. Não carrega firmware, não
boota SCP, não envia IPI, sem flash/reboot/UFS. Valores sintéticos —
nenhum timeout/limite aqui é fato do MT6899/rodin.
