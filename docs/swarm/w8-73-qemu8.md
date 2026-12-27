# w8-73-qemu8 — auditoria estatica do workflow QEMU (7.3, NAO-FLASHABLE, HW=0)

**NAO-FLASHABLE. HW = 0%. `authorizes=false` e
`probe_mt6899_proven=false` em todo veredito.** Zero flash/fastboot/
reboot de aparelho, zero escrita em UFS/GPT/particao, zero push a
partir deste staging. Passar aqui nao prova boot do rodin/MT6899 nem
autoriza gravar nada no POCO X7 Pro.

## O problema: o smoke atual e falso

O workflow `qemu-smoke` vigente roda, em essencia:

```sh
timeout 60 qemu-system-aarch64 -machine virt -cpu cortex-a57 -m 512 \
  -nographic -kernel /dev/null || true; echo QEMU_SMOKE_OK
```

Tres falsificacoes independentes, qualquer uma ja anula o PASS:

1. `-kernel /dev/null` — nao ha kernel; o QEMU nao boota coisa alguma.
2. `|| true` — mesmo se o QEMU falhar (e ele falha), o rc vira 0.
3. `echo QEMU_SMOKE_OK` incondicional — o sucesso e impresso sem ler
   um unico byte de serial. Nao ha initrd, console, marcador nem hash.

Ou seja: o job verde nao carrega informacao nenhuma sobre o kernel 7.3.

## Eixo novo vs lanes qemu anteriores

| Lane | Objeto auditado |
|---|---|
| w1-73-qemu | manifesto + argv fechado + log de boot |
| w3-73-qemu3 | gate de DT (virt vs rodin, FALSE_PASS_RISK) |
| w3-73-qemu4 | recibo offline gate+smoke |
| w21-73-qemu5 | bundle de runs, orcamento e claim x prova |
| w32-73-qemu6 | evidencia por run, anti-replay, parede 60s |
| w36-73-qemu7 | matriz cenario x tempo, recibo recomputado |
| **w8-73-qemu8** | **o proprio YAML/shell do CI que declara o smoke** |

Nenhuma lane anterior lia o workflow: um recibo honesto podia coexistir
com um job que finge rodar. Esta lane fecha a porta na fonte — o texto
que o CI executa — sem executar QEMU (offline, deterministico, <60s).

## Contrato do checker (`qemu8_audit.py` + `qemu8_check.py`)

Stdlib apenas, modulos unicos prefixados `qemu8_`. rc 0 =
`PASS_WORKFLOW_HONEST`, rc 3 = `REJECTED_FALSE_SMOKE` com `reasons[]`.
Fail-closed: ausencia, ambiguidade ou comentario no lugar de comando
reprovam; nada passa por omissao.

Invocacao real: `qemu-system-aarch64` em posicao de comando (apos
`timeout N`/`sudo`), nao citado em `echo` nem em comentario
(`NO_QEMU_INVOCATION`). **Todas** as invocacoes sao auditadas: uma
segunda falsa contamina o workflow inteiro.

Por invocacao, obrigatorio:

- `timeout N` com `0 < N <= 60` segundos (`TIMEOUT_MISSING`,
  `TIMEOUT_OVER_60`; `2m` tambem reprova — teto e do teste, 60s).
- `-kernel <artefato real>`: presente, fora de `/dev/*`, basename nao
  flashavel (`boot.img`, `vbmeta.img`, ...), sem rodin/mt6899
  (`KERNEL_MISSING`, `KERNEL_NOT_REAL_ARTIFACT`).
- `-initrd <artefato real>` idem; `-machine virt*` sem `accel=kvm`;
  `-append` com `console=ttyAMA0`; rede desligada (`-net none` ou
  `-nic none`); serial capturado (`> serial.log`, `tee`, `-serial file:`).
- Sem `-dtb/-drive/-hda/-pflash/-bios/-device/-netdev/-blockdev/...`
  (`FORBIDDEN_QEMU_FLAG`; `-dtb` rodin/mt6899 = `DTB_RODIN_FORBIDDEN`,
  inclusive nas formas `-dtb=mt6899-rodin.dtb`/`--dtb=...`, que
  escapavam da lista de flags — lane05). Machine `virt` usa o DTB
  gerado pela propria virt: o `mt6899-rodin.dtb` aponta GICv3
  @0x0c400000 e mt6577-uart @0x11001000, inexistentes na virt (GICv2
  @0x08000000, PL011 @0x09000000), entao falha de irqchip
  (`gic_of_init`/sem interrupt controller) e log vazio sao o esperado
  — nao prova de DT. Veredito carrega `dt_rodin_credited=false` e
  `dtb_source="virt-generated"`: smoke virt nao credita celula DT
  rodin.

No workflow inteiro, obrigatorio/proibido:

- `sha256sum -c` **antes** do QEMU (`KERNEL_SHA256_NOT_CHECKED`):
  procedencia do artefato, nao so o nome dele.
- `grep -q <marcador OK> <serial.log>` como comando real
  (`MARKER_GREP_MISSING`); grep em comentario nao conta.
- Echo de sucesso (`*OK*`/`*PASS*`/`*SUCCESS*`) so apos o grep, com
  `set -e` anterior ou `grep ... && echo` na mesma linha; senao
  `UNCONDITIONAL_SUCCESS_ECHO`. Step com `if: always()` + echo de
  sucesso = `ALWAYS_SUCCESS_STEP`; `exit 0` antes do grep =
  `EXIT0_SKIPS_MARKER_CHECK`.
- Mascara de rc em qualquer lugar: `|| true`, `|| :`, `|| echo`,
  `|| exit 0`, `; true` (`RC_MASKED_OR_TRUE`), `set +e`
  (`SET_PLUS_E_MASKS_RC`), `continue-on-error: true`
  (`CONTINUE_ON_ERROR_MASKS_RC`).
- Claim proibida no texto (autorizacao/flashavel/probe afirmados)
  = `FORBIDDEN_CLAIM_TRUE`. Vazio/binario/>256KiB reprova.

## Workflow honesto minimo (forma aprovada)

Ver `fixtures/good-honesto.yml`: `set -euo pipefail`, hash conferido,
`timeout 45 qemu-system-aarch64 -machine virt,accel=tcg ... -kernel
Image -initrd initramfs.cpio.gz -append "console=ttyAMA0 rdinit=/init"
-net none ... > serial.log 2>&1`, `grep -q` do marcador no serial e so
entao o echo. Se o kernel nao bootar, o grep falha, o step falha, o job
fica vermelho — que e o comportamento que um smoke deve ter.

## Fixtures e testes

- `fixtures/`: 29 workflows sinteticos — 3 bons (canonico, fronteira
  `timeout 60`, `-serial file:` + `-nic none`) e 26 negativos
  (>=12 exigidos), incluindo replica do smoke atual falso, kernel
  `/dev/zero`/`boot.img`, mascaras de rc, echo antes/sem grep, timeout
  61/`2m`/ausente, `-dtb` rodin, sem initrd/console/sha/serial, grep em
  comentario, QEMU so no echo, segunda invocacao falsa, rede ligada.
  `manifest.json` fixa veredito + codigo esperado de cada uma.
- `tests/test_swarm_w8_73_qemu8.py`: 19 testes unittest (fronteiras
  60/61, variantes de mascara, comentario nao e prova, CLI rc 0/3,
  tempo <60s), sem QEMU instalado e sem rede.

```sh
python3 lab/swarm/w8-73-qemu8/qemu8_check.py .github/workflows/qemu-smoke.yml --json
python3 lab/swarm/w8-73-qemu8/qemu8_check.py --fixtures lab/swarm/w8-73-qemu8/fixtures
python3 -m unittest discover -s tests -p 'test_swarm_w8_73_qemu8.py' -v
```

## Limites honestos

- Auditoria estatica prova a **forma** do workflow, nao o boot: um
  workflow honesto com kernel quebrado fica vermelho (correto), mas so
  o run real com `Image` 7.3 + initramfs emitindo o marcador prova o
  smoke — e mesmo esse prova so `virt` generico, nunca DTS/drivers do
  rodin/MT6899. HW segue 0%.
- O parser e de linhas/segmentos shell, nao um parser YAML completo:
  construcoes exoticas (ancoras, scripts externos chamados pelo step)
  caem no fail-closed (rejeitam por falta de prova visivel), nunca em
  PASS presumido. Script externo deve ser auditado como arquivo proprio.
- Trocar o workflow vigente pelo honesto e decisao do orquestrador;
  esta lane entrega o gate que impede a regressao ao smoke falso.
