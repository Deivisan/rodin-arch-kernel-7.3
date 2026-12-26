# w1-73-gates — gates G0–G5 (kernel 7.3 rodin)

**NAO-FLASHABLE.** Este lane só avalia um manifesto JSON de evidências.
Ele nunca grava, flasheia, reboota nem toca em UFS/GPT/partição, e não faz
push. Mesmo com G0–G5 todos PASS, o veredito é `PASS-NAO-FLASHABLE`
(pronto para revisão humana) — nunca uma autorização de flash. Flash exige
OK explícito do Deivison fora deste lane.

## Matriz gate × evidência

| Gate | Pergunta | Evidência exigida (fail-closed) |
|---|---|---|
| G0 identidade/proveniência | É o artefato certo, da árvore certa? | `commit_sha` = commit do manifesto (40 hex, sem placeholder), `tree_clean=true`, `source_tree=rodin-arch-kernel-7.3`, `artifact_sha256` |
| G1 estático | Passa nas checagens baratas? | `dtc_rc=checkpatch_rc=py_compile_rc=0`, `unit_tests_passed>=12`, `unit_tests_failed=0` |
| G2 build | Compila limpo? | `build_rc=0`, `compiler` não-vazio, `config_sha256`, `objects_built>=1`, `warnings=0` |
| G3 QEMU smoke | Boota em virt dentro do teto? | `qemu_rc=0`, `0<elapsed_s<=60`, marcos exatos em ordem (`Linux version 7.3` → `Kernel command line:` → `Run /init as init process` → `W1-73-QEMU-OK`), `panic_count=0` |
| G4 DT/hardware offline | DT e matriz fecham sem hardware? | `dtb_sha256`, `compatible` contendo `xiaomi,rodin` e `mediatek,mt6899`, `subsystems_passed=subsystems_total>=1`, `reserved_memory_checked=true` |
| G5 revisão humana | Humano revisou, com rede de segurança? | `approver=Deivison`, `approval_ref` não-vazio, `scope=review-only`, `rollback_plan_sha256`, `50<=battery_percent<=100`, `backup_verified=true` |

Todo gate carrega ainda `status="PASS"` exato, `checked_at` ISO-8601 com
timezone e `evidence_sha256` (hash do log/relatório que sustenta o gate).
Os `checked_at` são não-decrescentes de G0 a G5: gate fora de ordem temporal
reprova, porque a sequência é o sentido dos gates.

## Regras fail-closed

Qualquer dúvida reprova (exit 2), nunca passa por omissão:

- topo: `marker="NAO-FLASHABLE"`, `flashable=false` booleano exato
  (`"false"`, `0`, `true` reprovam), `lane="w1-73-gates"`,
  `kernel_version` 7.3.x (6.6 reprova), `commit_sha` 40 hex minúsculo;
- gates exatamente `G0`..`G5` — ausente ou extra (`G6`) reprova;
- campos exatamente os do schema — chave desconhecida ou faltante reprova
  em qualquer nível;
- `rc` só vale como int `0` exato (`false`, `"0"`, `-1` reprovam);
  bool nunca vale como número (`battery_percent=true` reprova);
- SHA-256 só 64 hex minúsculo e nunca placeholder repetido (`000…0`);
- token proibido em qualquer string do manifesto (artefato flashável,
  device node, ferramenta de flash/escrita) reprova na hora;
- `G5.scope` diferente de `review-only` reprova: aprovação registrada
  aqui é para revisão, jamais para flash.

## Uso

```sh
python3 lab/swarm/w1-73-gates/check_gates.py gates
python3 lab/swarm/w1-73-gates/check_gates.py check --manifest manifest.json
python3 -m unittest tests.test_swarm_w1_73_gates -v
```

Exit `0` = `PASS-NAO-FLASHABLE` (JSON com o placar por gate);
exit `2` = FAIL com o motivo no stderr.

`lab/swarm/w1-73-gates/manifest.example.json` mostra o schema completo com
hashes placeholder zerados — de propósito ele **reprova** no checker:
exemplo não é evidência. Preencher com hashes reais dos logs de cada gate
é o que transforma o exemplo num manifesto avaliável.

## Limites honestos

- O checker valida a *forma e a consistência* das evidências declaradas
  (hashes, rcs, ordem, tetos); ele não reexecuta dtc/build/QEMU nem confere
  o conteúdo dos logs — isso é papel dos lanes de cada subsistema e do
  lane QEMU, cujos `evidence_sha256` amarram o manifesto aos logs reais.
- Placar offline × HW continua separado: G0–G5 PASS não sobe percentual
  de hardware; número só sobe com prova em hardware, fora deste lane.
