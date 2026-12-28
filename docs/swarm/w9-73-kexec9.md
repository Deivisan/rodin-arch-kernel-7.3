# w9-73-kexec9 — politica kexec/kdump offline (kernel 7.3 rodin)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, `authorizes=false`.** G0–G5: **nenhum cumprido**.
Placar **54/190 intacto**. Esta lane nao carrega kernel destino, nao
dispara kdump, nao reboota, nao flasheia e nao toca UFS/GPT/particao;
staging local, sem push. O teto do checker e
`bloqueado-nenhum-gate-cumprido-nao-flashable` — nem cadeia sintetica
perfeita autoriza kexec; qualquer execucao futura exigiria gates reais,
evidencia de hardware e OK explicito do Deivison fora desta lane.

## Eixo novo

Nao havia lane `*kexec*`/`*kdump*` em `docs/swarm/` do repo 7.3: o eixo
e a **politica** de kexec/kdump antes de existir qualquer suporte —
cadeia de confianca da imagem destino, tamanho da reserva crashkernel
contra a RAM declarada, e a proibicao explicita de usar kexec como
atalho para pular boot/flash/gates.

| Regra | Mecanismo fail-closed |
|---|---|
| Cadeia destino | kernel+initramfs+dtb com sha256 por papel, elo `sha256(anterior\|papel\|sha)`, genese fixa, hash nunca reusado entre papeis |
| Destino real honesto | `destino_real.* = null` (hash, assinatura, chave, origem): sem fonte 7.3, inventar qualquer um reprova |
| CONFIG honesto | `config_73.* = null` (kexec/kexec_file/kdump/crash_dump/proc_kcore nao conferidos no 7.3) |
| crashkernel vs RAM | RAM declarada 12288 MiB (12 GiB); reserva desenho 256 MiB, faixa 128–512, teto 1/16 da RAM; percentual recomputado (208 = 2,08%) |
| Reserva nao aplicada | `aplicado_mib=null`, `medido=false`: e desenho, nao medicao nem cmdline real |
| Anti-atalho | `atalho_flash_permitido=false`, `atalho_boot_permitido=false`; lista exata de proibidas inclui load/exec, trigger, reboot/flash/boot via kexec, bypass de vbmeta, escrita UFS, troca de slot |
| Sem acao agora | `acoes_agora=[]`; string executavel contrabandeada reprova (normalizacao NFKD) |
| Tipos estritos | vazio, `"false"` string, bool como int, negativo, sha256 malformado/maiusculo e `rc!=0` reprovam |

A cadeia em `cadeia_sintetica` e **sintetica rotulada**
(`evidencia=false`, hashes de sementes de texto) so para o checker
recomputar elos — nao e imagem destino, nao e evidencia e nao sobe
percentual nenhum, offline nem HW.

## Uso

```sh
python3 lab/swarm/w9-73-kexec9/kexec9_gen.py       # regenera matriz+fixtures
python3 lab/swarm/w9-73-kexec9/kexec9_checker.py   # exit 0 = teto bloqueado ok
python3 lab/swarm/w9-73-kexec9/kexec9_checker.py lab/swarm/w9-73-kexec9/fixtures/fail-atalho-flash-true.json
python3 -B -m unittest tests.test_swarm_w9_73_kexec9 -v
```

Exit `1` lista os bloqueadores. Fixtures `fail-*.json` (≥12) cobrem
vazio, `"false"` string, bool-como-int, negativo, sha malformado,
`rc!=0`, autorizacao/flashable contrabandeados, HW>0, gate promovido,
placar inflado, RAM errada, reserva zero/negativa/maior que a RAM,
percentual que nao recomputa, aplicado/assinatura/hash/CONFIG
inventados, elo/anterior quebrados, hash reusado, cadeia como
evidencia, acao agora, proibicao removida, campo extra e contrabando.

## Limites honestos

- Reserva de 256 MiB e faixa 128–512 sao desenho proposto a partir da
  RAM declarada de 12 GiB; sem medicao do kernel de captura, do
  initramfs de dump ou do mapa de memoria real do MT6899, nao sao
  recomendacao aplicavel.
- Assinatura e exigida pela politica, mas mecanismo/chave do 7.3 nao
  foram conferidos: por isso `null`, nao um desenho de PKI inventado.
- Nada aqui prova que kexec/kdump funcionam no rodin; HW segue 0.
