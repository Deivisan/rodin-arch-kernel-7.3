# w15-73-namespaces15 — desenho de namespaces (kernel 7.3 rodin)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, `authorizes=false`.** G0–G5: **nenhum cumprido**.
Placar **54/190 intacto**. Esta lane nao cria namespace, nao entra em
namespace existente, nao cria container, nao reboota, nao flasheia e
nao toca UFS/GPT/particao; staging local, sem push. O teto do checker
e `bloqueado-nenhum-gate-cumprido-nao-flashable` — nem tabela de
decisao perfeita autoriza isolamento ou container; qualquer execucao
futura exigiria presenca conferida na fonte 7.3, gates reais,
evidencia de hardware e OK explicito do Deivison fora desta lane.

## Eixo: presenca null, sem container alegado

Namespace isola a **vista** de um recurso (montagem, hostname, IPC,
PIDs, rede, UID/GID, cgroup, relogios). Ele **nao e container**:
container e um conjunto (namespaces + limites de recurso + politica
de seguranca + rootfs/runtime), e **namespace sozinho nao e fronteira
de seguranca** — em especial user namespace nao privilegiado amplia
superficie de privilegio e exige avaliacao reforcada. Limites de
recurso sao dominio de `w9-73-cgroup9` e politica MAC de
`w9-73-lsm9`; esta lane referencia as duas e **nao as duplica**.

| Regra | Mecanismo fail-closed |
|---|---|
| Presenca null | `presenca.* = null` (CONFIG de namespaces/UTS/IPC/user/PID/net/time, suporte a criacao/entrada, entrada em proc, sysctl de maximo, user ns nao privilegiado): nao conferidos no 7.3/rodin, inventar qualquer um (inclusive numero de sysctl) reprova |
| 8 tipos no desenho | mount/uts/ipc/pid/net/user/cgroup/time em ordem fixa, cada um `presenca=null`, `criado_agora=false`, `exige_gates=true`; remover/trocar tipo reprova |
| Sem container alegado | `container.criado=false`, `quantidade_criada=0`, nenhum processo em namespace novo; runtime/imagem/nome/id/rootfs/rede/pid_init `null` |
| Relacao | referencia cgroup9/lsm9, nao duplica nem substitui; `namespace_eh_container=false`, fronteira unica `false`, container exige mais que namespace `true` |
| Decisao de desenho | 6 cenarios fixos (montagem, hostname, rede, mapeamento UID, container completo, urgente sem gates) com caminho e flag de container conferidos linha a linha; todos `exige_gates=true`, `autorizado_agora=false` |
| Resumo recomputa | tipos/cenarios/autorizados/namespaces/containers derivados das tabelas; qualquer criado/autorizado contado reprova |
| Politica | conferencia de presenca, avaliacao de privilegio do user ns, revisao de mapeamento UID, rede e propagacao de mount exigidas; container agora e atalhos proibidos |
| Sem acao agora | `acoes_agora=[]`; lista exata de proibidas (criar/entrar namespace, container, user ns sem avaliacao, fronteira unica, atalho, bypass vbmeta, UFS, slot); string executavel contrabandeada reprova (normalizacao NFKD) |
| Tipos estritos | vazio, `"false"` string, bool como int, negativo e `rc!=0` reprovam |

## Uso

```sh
python3 lab/swarm/w15-73-namespaces15/namespaces15_gen.py
python3 lab/swarm/w15-73-namespaces15/namespaces15_checker.py
python3 lab/swarm/w15-73-namespaces15/namespaces15_checker.py lab/swarm/w15-73-namespaces15/fixtures/fail-container-criado.json
python3 -B -m unittest tests.test_swarm_w15_73_namespaces15 -v
```

Exit `1` lista os bloqueadores. Fixtures `fail-*.json` (≥12) cobrem
vazio, `"false"` string, bool-como-int, negativo, `rc!=0`,
autorizacao/flashable contrabandeados, HW>0, gate promovido, placar
inflado, presenca/sysctl inventados, tipo criado/removido/trocado,
container criado/runtime/imagem inventados, namespace-como-container
ou fronteira unica, duplicar cgroup9/substituir lsm9, decisao
autorizada/sem gates/caminho trocado, resumo que nao recomputa,
container permitido, acao agora, proibicao removida, campo extra e
contrabando.

## Limites honestos

- A tabela de tipos/decisao e desenho conceitual generico; nao afirma
  que qualquer namespace exista, compile ou funcione no MT6899/7.3.
- User ns nao privilegiado, sysctl e suporte a criacao/entrada nao
  foram conferidos, por isso `null` — nem o valor "tipico" entra.
- Nada aqui prova suporte em hardware nem isolamento real; HW segue 0.
