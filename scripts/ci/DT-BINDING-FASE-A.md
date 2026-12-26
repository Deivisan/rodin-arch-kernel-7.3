# dt-binding fase A — o que o job `dtbs-check` prova (e o que não prova)

NAO-FLASHABLE, HW=0. Base: main `c05b172` (pós-LTS 7.3).

## Por que fase A, e não `dt_binding_check`/`dtbs_check` upstream já

Medido em `c05b172`: o repo é overlay; `scripts/ci/mini-build.sh` busca a
árvore pinada v7.3.11 (`5e357b17…`) e copia defconfig/DTSI/dt-bindings/
drivers, mas **não copia `Documentation/`** — os 22 bindings YAML
versionados nunca entram na árvore onde `make dt_binding_check` rodaria.
Não há `dtschema` pinado (versão+hash) nem prova de que os `$ref`
upstream (`/schemas/types.yaml`, `panel-common.yaml`,
`/schemas/regulator/mediatek,mt6363-regulator.yaml#`, i2c/spi-controller)
resolvem na base pinada, nem triagem dos warnings que o DTB real
geraria contra schemas genéricos. Ligar o comando upstream agora seria
nascer vermelho por infra ou verde fake com mascaramento — os dois
proibidos. A fase A é o gate honesto que já morde hoje.

## Fase A (este patch)

Job paralelo `dtbs-check` em `ci-dtbs.yml` (adaptado do
mini-build.yml na integracao pos-LTS com o ci-paralelo) (ubuntu-24.04, timeout 10,
actions por SHA, artifact fail-closed) rodando
`scripts/ci/dt-binding-check.sh`:

1. Mutantes (`tests/test_dt_binding_shape.py`): sem `examples`,
   fechamento aberto (`unevaluatedProperties: true`), fraco sem exceção,
   exceção vencida, `$id` errado, example com `status okay` — cada um
   obrigado a falhar nomeando o binding.
2. Checker estrito (`check-binding-shape.py`) sobre os 22 bindings:
   conjunto exato vs `dt-binding-expected.txt`; `$id`/`$schema`/
   maintainers/title/required/compatible const-enum; `examples` com
   compatible e sem `okay`; fechamento forte ou exceção nomeada com
   prazo em `dt-binding-exceptions.txt` (12 fracos pré-existentes,
   vencem 2027-01-31; exceção obsoleta/vencida = FAIL).
3. Cobertura publicada no artifact: compatibles de schema × 1ª posição
   no DTS (nó sem schema passa em silêncio no `dtbs_check` futuro — o
   número impede inflar o verde) + inventário de `$ref` não resolvidos.

Verde da fase A **não** credita célula de binding como provada por
`dt-validate` e não valida o DTB contra schema. Credita só: forma,
conjunto e exceções sob controle, com mutante mordendo.

## Fase B (upstream) — implementada, ver DT-BINDING-FASE-B.md

Job `dtbs-upstream` + `dt-binding-upstream.sh` (base `0fadc99`).
Pré-requisitos originais, nesta ordem, sem afrouxar schema:

1. Overlay copia `Documentation/devicetree/bindings/**` p/ a árvore
   pinada, colisão com arquivo upstream diferente = FAIL.
2. `scripts/ci/requirements-dtbs.txt`: `dtschema`+`yamllint` versão
   exata + hashes, versão escolhida e testada antes (bump = commit
   próprio); venv do job; `dt-doc-validate`/`dt-mk-schema`/
   `dt-validate` ausentes = FAIL, nunca skip.
3. `DT_SCHEMA_FILES` gerado da lista esperada (contagem conferida) e
   `make ARCH=arm64 dt_binding_check DT_SCHEMA_FILES=…` (schemas +
   examples; schema quebrado é pulado pelo `dtbs_check`, por isso vem
   antes).
4. `make ARCH=arm64 CHECK_DTBS=y DT_SCHEMA_FILES=…
   mediatek/mt6899-rodin.dtb` — só o DTB rodin. Warning do nosso DTB =
   corrigir DTS/schema com fonte ou exceção nomeada com prazo/dono.
5. Mutantes upstream em cópia temporária, obrigados a falhar nomeando
   propriedade/schema: propriedade inventada em nó com schema,
   `required` removido (`#clock-cells`), example quebrado.
6. Trocar os 12 `additionalProperties:false` por
   `unevaluatedProperties:false` por subsistema (dono da lane) e
   esvaziar as exceções; pode expor propriedade real não declarada —
   corrigir no schema/DTS, nunca abrir p/ `true`.
7. Artifact: log, `pip freeze`, lista de schemas, cobertura, DTB +
   sha256. Só então re-auditar células (sobe só nó que o
   `dt-validate` de fato cobriu). HW continua 0.
