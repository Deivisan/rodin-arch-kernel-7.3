<p align="center">
  <img src="docs/assets/banner-rodin-73.webp" alt="rodin-arch-kernel-7.3 — Linux 7.3 · Arch Linux ARM · POCO X7 Pro" width="100%">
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
  <img alt="placar" src="https://img.shields.io/badge/offline-em%20re--auditoria-a06bff?style=for-the-badge">
  <img alt="hw" src="https://img.shields.io/badge/hardware-0%2F190-orange?style=for-the-badge">
</p>

> [!CAUTION]
> **NAO-FLASHABLE.** Este kernel **não** deve ser gravado no aparelho.
> Zero flash, zero reboot de teste, zero escrita em UFS/GPT/partições e zero
> playback DL0/FS19xx até os gates fecharem **e** houver OK explícito do
> Deivison nomeando a ação. Tudo que toca hardware nasce `disabled` e
> fail-closed: sem provider provado, não liga.

---

## 📊 Status atual — 27/12/2026

```
🐧 Linux 7.3   placar em re-auditoria (ver abaixo, sem número inflado)
📱 Hardware    ░░░░░░░░░░   0,00% HW=0  (0/190 — nada provado no aparelho)
🌿 Branch      só main
📌 base        main (sem SHA pinado aqui: apodrece a cada push)
🟠 CI          ver Actions no HEAD atual; verde só com run success completo no mesmo SHA
🏷️ Tags        marco-7.3-895d88a · lts-7.3-c05b172
```

**Placar honesto:** até a re-auditoria fechar célula a célula com prova
executada no mesmo HEAD, **nenhuma porcentagem nova é afirmada** (nenhuma % oficial nova).
Todos os números vivos estão reconciliados abaixo, cada um com rótulo e
SHA/estado — nenhum deles, sozinho, é "o placar atual":

| Número | Rótulo | SHA / estado |
|---|---|---|
| 137/190 stale = 72,11% stale (137 provada / 38 parcial / 15 não) | último fechado, **stale** — não vale para HEADs posteriores | fechado @ `524f775`; delta posterior sem prova verde no mesmo HEAD |
| 66 provada / 119 parcial / 5 não (de 190) | re-auditoria **não oficial**, régua de toque mista entre lanes (artefato vs. subsistema/DTB) | @ `555161c`, CI desse HEAD vermelho/cancelado; não é % oficial |
| 156/190 refutado = 82,11% refutado | **refutado** em re-auditoria — não se confirmou na main | divulgado externamente, refutado; não usar |
| 153/190 refutado | **refutado** — rotulado/removido dos arquivos vivos (docs+checker Panthor, noite-0650 placar) | presente na main @ `555161c`; não usar |
| pin 54/190 | piso imposto na main, constante hardcoded **sem lista de células** | README/checkers na main @ `555161c` |
| estrito 37/190 = 19,47% | auditado estrito, constante hardcoded **sem lista de células** (as 17 pin−estrito não são nomeadas) | README/checkers na main @ `555161c` |
| hardware 0/190 HW=0 = 0,00% HW=0 | **NAO-FLASHABLE** — nada provado no aparelho | estado atual, independente de SHA offline |

Fechar uma % nova exige: HEAD com CI verde cobrindo o delta + passada
única nas 190 células com régua de toque decidida. Hardware segue
**0/190**.

| Prova | Resultado |
|---|---|
| Marco | `895d88a`, CI verde completo 20m39s (26/12), tag `marco-7.3-895d88a` |
| LTS | `c05b172`, CI verde 16m01s, tag `lts-7.3-c05b172` |
| Build PC | Image + DTB + QEMU até `Run /init` provados no PC de casa |
| Série de patches | 129 patches integrados, apply-check no CI |
| Bindings | 75 arquivos `.yaml` em `Documentation/devicetree/bindings/` (contados na árvore da main em 27/12/2026), dt_binding_check no `ci-dtbs`, ratchet de compatibles |
| CI atual | 8 workflows: 6 `ci-*` paralelos fail-closed + `kernel-modal` (pausado) + `qemu-smoke`; verde só com run `success` completo no mesmo SHA |

## 🏃 Runner Modal (pausado)

Runner self-hosted efêmero do GitHub Actions em sandbox Arch Linux x64
(cross `aarch64-linux-gnu-`, 32 cores físicos/128 GiB, `-j64`, ccache em
Volume persistente) foi **provado**: build verde em 7m41s, sandbox
desliga sozinho ao fim do job. **Uso pausado por decisão do Deivison**
(configuração em curso em outra frente) — não disparar sem liberação.
Repo privado com self-hosted não consome minutos do GitHub.

## 🧩 O que tem aqui

<p align="center">
  <img src="docs/assets/bringup-mt6899.webp" alt="MT6899 bring-up fail-closed: subsistemas disabled, uart0 okay" width="100%">
</p>

- **DTS real do MT6899/rodin** — clocks, pinctrl, IOMMU/SMI, USB (MTU3,
  não DWC3), display, touch, GPU Mali-G720 (Panthor, nunca Panfrost),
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

## 🚀 Build (offline, sem flash)

```bash
bash scripts/ci/mini-build.sh
bash scripts/build-rodin-dtb.sh
bash scripts/qemu-smoke-rodin.sh --self-test
```

Build pesado no PC de casa (`-j12 nice -n 10`, 1 por vez). Artefatos
(`Image`, `.dtb`) não são versionados.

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
