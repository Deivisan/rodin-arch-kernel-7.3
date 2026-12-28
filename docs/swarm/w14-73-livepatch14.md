# w14-73-livepatch14 — desenho livepatch x kexec (kernel 7.3 rodin)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, `authorizes=false`.** G0–G5: **nenhum cumprido**.
Placar **54/190 intacto**. Esta lane nao carrega modulo, nao habilita
patch, nao troca kernel, nao reboota, nao flasheia e nao toca
UFS/GPT/particao; staging local, sem push. O teto do checker e
`bloqueado-nenhum-gate-cumprido-nao-flashable` — nem tabela de decisao
perfeita autoriza livepatch ou kexec; qualquer execucao futura exigiria
presenca conferida na fonte 7.3, gates reais, evidencia de hardware e
OK explicito do Deivison fora desta lane.

## Eixo novo, sem duplicar kexec9

A lane `w9-73-kexec9` ja cobre a politica de kexec/kdump (cadeia da
imagem destino, reserva crashkernel, anti-atalho). Esta lane **nao a
duplica**: sem cadeia de destino, sem crashkernel, sem calculo de RAM.
O eixo aqui e a **relacao de desenho** entre os dois mecanismos:

- **Livepatch** corrige funcoes do kernel em execucao, sem reboot e
  sem trocar o kernel inteiro — alcance estreito, por funcao.
- **Kexec** substitui o kernel inteiro (com reboot logico); captura
  de crash dump e dominio dele (kexec9), nao do livepatch.
- Nenhum substitui o outro, nenhum e atalho de flash/boot e **ambos
  exigem gates**. Mudanca de ABI/estrutura, parametro de boot ou DTB
  nao cabe em livepatch: e kernel novo pelo boot normal com gates.

| Regra | Mecanismo fail-closed |
|---|---|
| Presenca null | `presenca.* = null` (CONFIG livepatch/ftrace/module-sig/kallsyms, interface sysfs, modelo de consistencia, suporte arm64): nao conferidos no 7.3/rodin, inventar qualquer um reprova |
| Sem patch aplicado | `patch.aplicado=false`, `quantidade_aplicada=0`, modulo nao carregado, sem transicao; nome/sha256/assinatura/chave/funcoes-alvo/versao-base/origem `null` |
| Relacao kexec | referencia `w9-73-kexec9`, `duplica_kexec9=false`, nenhum substitui o outro, `ambos_exigem_gates=true`, `ambos_sao_atalho_flash=false` |
| Decisao de desenho | 5 cenarios fixos (funcao isolada, ABI/estrutura, boot/DTB, crash dump, urgente sem gates) com caminho e reboot do desenho conferidos linha a linha; todos `exige_gates=true`, `autorizado_agora=false` |
| Resumo recomputa | cenarios/autorizados/patches derivados da tabela e do estado; autorizado ou patch contado reprova |
| Politica | assinatura, hash, reversibilidade, consistencia e conferencia de presenca exigidos; atalho flash/boot proibido |
| Sem acao agora | `acoes_agora=[]`; lista exata de proibidas (carregar/habilitar/desabilitar/forcar transicao, sem assinatura, atalhos, bypass vbmeta, UFS, slot); string executavel contrabandeada reprova (normalizacao NFKD) |
| Tipos estritos | vazio, `"false"` string, bool como int, negativo e `rc!=0` reprovam |

## Uso

```sh
python3 lab/swarm/w14-73-livepatch14/livepatch14_gen.py       # regenera matriz+fixtures
python3 lab/swarm/w14-73-livepatch14/livepatch14_checker.py   # exit 0 = teto bloqueado ok
python3 lab/swarm/w14-73-livepatch14/livepatch14_checker.py lab/swarm/w14-73-livepatch14/fixtures/fail-patch-aplicado.json
python3 -B -m unittest tests.test_swarm_w14_73_livepatch14 -v
```

Exit `1` lista os bloqueadores. Fixtures `fail-*.json` (≥12) cobrem
vazio, `"false"` string, bool-como-int, negativo, `rc!=0`,
autorizacao/flashable contrabandeados, HW>0, gate promovido, placar
inflado, presenca inventada, patch aplicado/modulo/transicao, sha e
assinatura inventados, duplicar ou substituir kexec9, decisao
autorizada/sem gates/caminho ou reboot trocados, resumo que nao
recomputa, atalho, acao agora, proibicao removida, campo extra e
contrabando.

## Limites honestos

- A tabela de decisao e desenho conceitual generico dos mecanismos;
  nao afirma que livepatch exista, compile ou funcione no MT6899/7.3.
- Consistencia, reversibilidade e assinatura sao exigencias de
  politica; mecanismo concreto nao foi conferido, por isso `null`.
- Nada aqui prova suporte em hardware; HW segue 0.
