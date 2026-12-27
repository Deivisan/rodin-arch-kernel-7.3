# Régua única de toque — placar offline (fail-closed)

Estado: **NAO-FLASHABLE, HW=0/190.** Esta régua não afirma porcentagem nova;
ela só decide quando uma célula pode continuar `provada` após um delta.

## Regra

Uma célula só pode estar `provada` se valer uma destas condições:

1. nem o artefato da célula nem a cobertura dela foram tocados no delta; ou
2. algo foi tocado, mas existe prova verde no HEAD auditado cobrindo a célula.

"Cobertura" é tudo o que sustenta a prova da célula além do artefato:
DTB e `.dtsi` incluídos nele, `rodin_defconfig`/fragmentos, workflow/CI,
runner (`run-lane-tests.sh`, guardas), baseline/expected de dt-binding e
`mini-build.sh`, conforme o tipo da célula. Toque em arquivo de cobertura
conta mesmo que as linhas/símbolos do subsistema pareçam inalterados —
provar que o toque não cobre a célula exige prova verde no HEAD, não
inspeção otimista do diff.

Se o artefato **ou** a cobertura foram tocados no delta e não há prova
verde no HEAD cobrindo a célula, o estado é `suspensa` (contada como
parcial no placar), nunca `provada`. Prova ancestral verde não re-pina
célula tocada. **Dúvida = suspensa**: campo desconhecido, cobertura
incerta ou prova ambígua rebaixam, nunca promovem.

Exemplos: `dt` com `.dtsi` incluído alterado e `ci-dtbs` cancelado no
HEAD = suspensa; `defconfig` com `rodin_defconfig` tocado e guardas
vermelhas = suspensa; `doc`/`checker`/`test` com runner/guardas tocados
e testes vermelhos = suspensa; `patch` com apply-check verde no HEAD =
provada mantida, mesmo com cobertura tocada.

## Checker

`scripts/check_regua_toque.py` (stdlib) aplica a régua sobre um CSV com
colunas `id,artefato_tocado,dtb_defconfig_workflow_tocado,prova_verde_head,estado`
(booleanos `sim`/`nao`; estados `provada`/`parcial`/`suspensa`/`nao`).
Ele reprova (exit 1) qualquer célula `provada` com artefato ou cobertura
tocados sem prova verde no HEAD, e também CSV malformado, id duplicado,
booleano/estado desconhecido (fail-closed). Uso:

```sh
python3 scripts/check_regua_toque.py celulas.csv
```
