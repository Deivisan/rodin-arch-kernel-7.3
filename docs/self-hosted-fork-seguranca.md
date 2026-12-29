# Self-hosted x fork — segurança (kernel 7.3, NAO-FLASHABLE, HW=0)

Repo público + runner self-hosted persistente (`deivibuild-d8`,
labels `[self-hosted, Linux, ARM64, d8, kernel]`, na tailnet) é o
risco central: código de `pull_request` de fork executando na D8
teria acesso à máquina e à rede interna.

## Estado (@5317155 + este patch)

- Só duas tuplas self-hosted existem, ambas **dispatch-only**:
  `kernel-modal/build` (efêmero) e `kernel-d8/build` (D8).
  `scripts/ci/check-self-hosted-fork.py` impõe arquivo+job+runs-on+
  triggers exatos, sem `secrets.*` alcançável, sem job reutilizável
  (`uses:`), sem runs-on dinâmico/matrix/quoted/multilinha.
- Gates de push/PR (`ci-build`, `qemu-smoke`, `ci-dtbs`, leves)
  seguem hosted `ubuntu-24.04` pinado — PR de fork mantém gate
  pesado sem tocar a D8.
- Trava real (defesa em profundidade não basta: PR edita o próprio
  workflow e roda antes de qualquer guarda reprovar): settings
  `fork-pr-contributor-approval=all_external_contributors`
  (conferido via API) + nunca aprovar PR externo sem ler o diff de
  `.github/workflows/**`.

## Migração fase 1 (ci-build -> D8) — NÃO neste patch

Migrar `ci-build` para push+dispatch sem `pull_request` na D8 só
depois de: (1) run `kernel-d8` dispatch verde no SHA candidato
(prova toolchain clang-18 pinada, disco, ccache, duração/fila);
(2) trocar a tupla do checker no mesmo commit atômico
(workflow+guardas+checker); (3) aceitar perder o gate pesado em
PR (leves+qemu/dtbs hosted seguem) e serializar push main num
runner só. Até lá, `ci-build` self-hosted reprova na trava.

## Rollback

Reverter o commit deste patch volta `kernel-d8` à forma anterior
(dispatch-only continua); remover o workflow inteiro também é
seguro — nenhum gate depende dele.
