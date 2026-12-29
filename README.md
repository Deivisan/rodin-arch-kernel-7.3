<p align="center">
  <img src="docs/assets/banner-rodin-73.png" alt="rodin-arch-kernel-7.3 — Linux 7.3.11 · Arch Linux ARM · POCO X7 Pro · offline 85,26% @04c4667 · CI 7/7 @04c4667 · NAO-FLASHABLE" width="100%">
</p>

<h1 align="center">rodin-arch-kernel-7.3</h1>

<p align="center">
  <b>Linux 7.3 mainline-style para Arch Linux ARM no POCO X7 Pro</b><br>
  codename <code>rodin</code> · SoC MediaTek <code>MT6899</code> · aarch64
</p>

<p align="center">
  <img alt="status" src="https://img.shields.io/badge/status-NAO--FLASHABLE-red?style=for-the-badge">
  <img alt="kernel" src="https://img.shields.io/badge/kernel-Linux%207.3.11-00ff88?style=for-the-badge&logo=linux&logoColor=black">
  <img alt="arch" src="https://img.shields.io/badge/Arch%20Linux-ARM-36e0ff?style=for-the-badge&logo=archlinux&logoColor=black">
  <img alt="checkpoint" src="https://img.shields.io/badge/checkpoint-28%2F12%2F2026-a06bff?style=for-the-badge">
  <img alt="CI 7/7 @04c4667" src="https://img.shields.io/badge/CI-7%2F7%20%4004c4667-00ff88?style=for-the-badge">
  <img alt="hw" src="https://img.shields.io/badge/hardware-0%2F190-orange?style=for-the-badge">
</p>

> [!CAUTION]
> **NAO-FLASHABLE.** Este kernel **não** deve ser gravado no aparelho.
> Zero flash, zero reboot de teste, zero escrita em UFS/GPT/partições e zero
> playback DL0/FS19xx até os gates fecharem **e** houver OK explícito do
> Deivison nomeando a ação. Tudo que toca hardware nasce `disabled` e
> fail-closed: sem provider provado, não liga.

---

📱 **Quer saber como está o Arch Linux no celular, sem detalhes técnicos?** [Veja o status público ilustrado do port (6.6.166 e 7.3)](docs/STATUS-PORT.md).

## 📊 Status atual — checkpoint 28/12/2026

```
🐧 Linux 7.3.11  offline 85,26% @04c4667 (162/190 @04c4667, teto defensável 87,37% @04c4667; 169/190 não ratificado)
📱 Hardware      ░░░░░░░░░░  0/190 HW=0 (nada provado no aparelho)
🌿 Branch        só main, consolidada
📌 Checkpoint    7ad134b — CI 7/7 verde no mesmo SHA
🏷️ Release       checkpoint-2026-12-28 (prerelease; Image + DTB + System.map + SHA256SUMS)
```

**Placar real offline auditado: 85,26% @04c4667** — 162/190 @04c4667
(162 provada / 24 parcial / 4 não), teto defensável 87,37% @04c4667 (166/190 @04c4667); 88,95% @04c4667
(169/190 @04c4667) **não ratificado**. Re-auditoria célula a célula sobre SHA com CI 7/7
verde no mesmo commit. Já há CI 7/7 também em `7ad134b`
(checkpoint 28/12/2026, release `checkpoint-2026-12-28`); o delta
`04c4667...7ad134b` tocou também sanitização em DTS/defconfig, então
o placar segue rotulado @04c4667 até a re-auditoria de transferência
ser registrada — número não transfere por presunção.
Hardware segue **0/190 HW=0**, separado do offline: compilar e linkar
não é funcionar no aparelho.

📦 **Release do checkpoint:**
[checkpoint-2026-12-28](https://github.com/Deivisan/rodin-arch-kernel-7.3/releases/tag/checkpoint-2026-12-28)
— Image, DTB `mt6899-rodin`, System.map e SHA256SUMS do build verde.
**Não recomendado flashar** (NAO-FLASHABLE). A release/tag
`checkpoint-2026-12-27` não existe mais (substituída pela de
28/12; links antigos para ela dão 404) — a vigente é só a
`checkpoint-2026-12-28` acima.

| Número | Rótulo | SHA / estado |
|---|---|---|
| 162/190 @04c4667 = 85,26% @04c4667 | **placar real offline auditado @04c4667** (transferência @7ad134b pendente de re-auditoria) | CI 7/7 verde no mesmo SHA |
| 166/190 @04c4667 = 87,37% @04c4667 | teto defensável offline sem hardware (169/190 @04c4667 = 88,95% @04c4667 não ratificado) | idem |
| 137/190 stale = 72,11% stale | stale — superado pela re-auditoria | não usar como atual |
| 156/190 refutado = 82,11% refutado | **refutado** em re-auditoria | não usar |
| hardware 0/190 HW=0 | **NAO-FLASHABLE** — nada provado no aparelho | estado atual |

| Prova | Resultado |
|---|---|
| Checkpoint | `7ad134b` (28/12/2026), CI 7/7 success no mesmo SHA (guardas, testes-a, testes-b, dtbs, apply-check, qemu-smoke, build); placar auditado @04c4667 (27/12/2026) |
| QEMU | Image boota na machine `virt` até `Run /init` |
| Marco | `895d88a`, CI verde completo 20m39s (26/12), tag `marco-7.3-895d88a` |
| LTS | `c05b172`, CI verde 16m01s, tag `lts-7.3-c05b172` |
| Série de patches | 143 arquivos em `patches/rodin/`, apply-check no CI |
| CI | 7 workflows de CI fail-closed + `kernel-modal` (manual, uso pausado; não desabilitado) |

## 🏃 Runner Modal (pausado)

Runner self-hosted efêmero manual do GitHub Actions em sandbox
Arch Linux x64 (cross `aarch64-linux-gnu-`, `-j64`, ccache em
Volume persistente) foi
**provado**: build verde em 7m41s, sandbox desliga sozinho ao fim do
job. **Uso pausado por decisão do Deivison** — o workflow não está
desabilitado no GitHub Actions, só não é disparado; o caminho atual
é só GitHub CI.

## 🧩 O que tem aqui

<p align="center">
  <img src="docs/assets/bringup-mt6899.png" alt="MT6899 bring-up fail-closed: só uart0 okay, resto disabled · offline 85,26% @04c4667 · CI 7/7 @04c4667 · NAO-FLASHABLE" width="100%">
</p>

- **DTS real do MT6899/rodin** — clocks, pinctrl, IOMMU/SMI, USB (MTU3,
  não DWC3), display, touch, GPU Mali-G720 (identidade G615xG720 a confirmar, issue #17; Panthor, nunca Panfrost),
  modem CCCI, connsys, câmera, áudio, thermal LVTS, charger, NFC,
  fingerprint, PCIe, APU, SCP/sensorhub — **tudo `disabled`**,
  valores vendor-verbatim, só `uart0` `okay`.
- **Drivers esqueleto fail-closed** — validam contrato e recusam probe
  até o provider existir.
- **defconfig fonte única** com regen e checkers fail-closed no CI.
- **CI honesto** — sem script/prova é FAIL, nunca PASS mascarado.

## 🛠️ Metodologia

1. Lanes locais em staging/worktree, sem branch remota nova.
2. Integração em lote único na `main`, a única branch remota.
3. Fail-closed sempre: teste negativo, nó novo nasce `disabled`.
4. Placar só com prova executada + re-auditoria; staging não credita.
5. Hardware só conta medido no aparelho, com OK nomeado.

## 📚 Documentação

Índice mestre hiperlinkado em **[docs/README.md](docs/README.md)**:
[arquitetura](docs/ARQUITETURA.md) ·
[gates e placar](docs/GATES-E-PLACAR.md) ·
[CI e release](docs/CI-E-RELEASE.md) ·
[subsistemas](docs/subsystems/README.md) ·
[como contribuir](CONTRIBUTING.md) ·
[glossário](docs/GLOSSARIO.md).

## 🚀 Build (offline, sem flash)

Clonar **só este repo** compila do começo ao fim: o script baixa a
árvore upstream pinada (v7.3.11) na primeira compilação e aplica o
overlay rodin. Receita completa, dependências apt e pacman e caminho
offline em **[docs/BUILD.md](docs/BUILD.md)**.

Debian/Ubuntu (clang/lld 18 pinados):

```bash
git clone https://github.com/Deivisan/rodin-arch-kernel-7.3
cd rodin-arch-kernel-7.3
LLVM_SUFFIX=-18 EXPECTED_LLVM_MAJOR=18 JOBS=4 bash scripts/ci/mini-build.sh
```

No Arch Linux o comando é sem `LLVM_SUFFIX`/`EXPECTED_LLVM_MAJOR`
(clang do sistema) — ver [docs/BUILD.md](docs/BUILD.md).

Saída: `Image` + `mt6899-rodin.dtb` + `System.map`. Não gera
`boot.img` nem pacote de flash.

## ⚠️ Avisos que salvam o aparelho

- Preferir `fastboot reboot` + segurar Volume Up; não usar
  `fastboot reboot recovery` por rotina de agente (prudência).
- Kernel 6.18 de terceiros é **NO_GO** em unidades de 12 GB.
- Touch sem IRQ/evdev e modem sem READY também no kernel validado em
  hardware — falha igual não invalida o port, mas nada liga sem
  root-cause provado.

---

<p align="center">
  Feito no ecossistema <b>DeiviTech</b> · Arch Linux ARM · kernel na raça, prova antes de porcentagem 🐧
</p>
