# Pull requests — histórico e estado

> Estado conferido em 27/12/2026. Este repositório trabalha com **main
> única**: o trabalho entra consolidado em lote na `main`, com CI verde no
> mesmo SHA. PR aqui é registro de consolidação, não fila de lanes soltas.
> Kernel **NAO-FLASHABLE**, hardware 0/190 — ver [README](../README.md).

## Resumo

| PR | Branch | Estado | Criado | Entrega |
|---|---|---|---|---|
| [#1](https://github.com/Deivisan/rodin-arch-kernel-7.3/pull/1) | `swarm/73-real-qemu-smoke` | ✅ merged | 26/12/2026 | Smoke QEMU fail-closed (magic arm64/DTB, timeout ≤60s, panic/timeout = FAIL), substituindo workflow que passava sem provar |
| [#2](https://github.com/Deivisan/rodin-arch-kernel-7.3/pull/2) | `swarm/73-real-integrator-v2` | ✅ merged | 26/12/2026 | Base DTS real MT6899/rodin consolidada (22 lanes), só `uart0` okay, resto `disabled`, dtc PASS |
| [#3](https://github.com/Deivisan/rodin-arch-kernel-7.3/pull/3) | `swarm/73-consolidada` | ✅ merged | 26/12/2026 | União de todas as lanes na branch única: patches, DTS, drivers, testes e scripts (267 arquivos) |

**Nenhum PR aberto** em 27/12/2026, nenhum obsoleto ou duplicado para
fechar. Os três constam merged no mesmo instante porque o merge foi feito
localmente e empurrado de uma vez; o #3 absorveu o #1 e o #2 (mesmos SHAs),
e os três heads são ancestrais da `main` atual. Tudo depois de 26/12 —
checkpoint `04c4667` com CI 7/7, placar offline auditado, README/receita
de build e fixes de CI — é empilhamento direto sobre o #3 na main única.

## Como propor mudança

1. Leia o [CONTRIBUTING](../CONTRIBUTING.md) e o [README](../README.md)
   (travas NAO-FLASHABLE valem para qualquer PR).
2. Abra issue antes para gate/hardware; tarefa pequena pode ir direto.
3. PR pequeno, um tema, com prova executada (CI local ou workflow) e o
   template preenchido — inclusive o que **não** foi provado.
4. Nada que ligue hardware (`status = "okay"`) sem provider provado,
   prova e OK explícito do mantenedor.

## Relacionados

- [README](../README.md) — status, placar e travas
- [docs/BUILD.md](BUILD.md) — receita de compilação (clonar só este repo)
- [docs/roadmap.md](roadmap.md) — próximas fases
- [docs/subsystems/README.md](subsystems/README.md) — mapa por subsistema
