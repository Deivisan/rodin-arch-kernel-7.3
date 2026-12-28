# w14-73-landlock14 — Landlock: presença null, desenho de ruleset, sem policy aplicada (kernel 7.3 rodin)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** G0–G5:
**nenhum cumprido**. Sem push/flash/reboot/UFS nesta lane.

Não duplica `w9-73-lsm9` (stacking, major único, permissive/enforcing,
gate de transição): o eixo aqui é só o **Landlock**, o LSM minor de
sandbox não-privilegiado auto-imposto — um processo cria um ruleset
(`landlock_create_ruleset`/`add_rule`) e se restringe
(`landlock_restrict_self`); não há arquivo de policy de sistema nem
modo permissive/enforcing. Por isso esta lane não fala de política
carregada: fala de **presença** (null) e de **desenho de ruleset**
(sintético).

## O que esta lane desenha (não mede, não aplica)

| Pergunta | Regra fail-closed |
|---|---|
| Presença no 7.3 | `config_security_landlock`, `landlock_na_lista_lsm`, `abi_version_medido`, `syscalls_presentes`, `prova` são **null** — sem config/log/syscall nesta lane, nada é alegado |
| Policy aplicada | nenhuma: `aplicado/medido/ruleset_criado/restrict_self_executado/policy_aplicada=false`; checker reprova qualquer `true` |
| ABI × direito | tabela direito→ABI mínima recomputada: fs básico ABI1, `refer` ABI2, `truncate` ABI3, net (`bind_tcp`/`connect_tcp`) ABI4, `ioctl_dev` ABI5, escopos (`abstract_unix_socket`/`signal`) ABI6; direito acima da ABI declarada rejeita; ABI fora de 1–6 é fora-do-desenho (não afirma inexistência) |
| allowed ⊆ handled | invariante central: `allowed_access` de uma regra nunca excede o `handled_access` do domínio; exceder rejeita |
| Regras | `path_beneath` só fs e sem porta; `net_port` só net, porta int 1–65535 (bool/negativo/fora rejeitam); allowed vazio/duplicado/desconhecido rejeita |
| restrict_self | desenho exige `no_new_privs=true` (sem ele, e sem CAP_SYS_ADMIN fora do desenho, a auto-restrição falharia); handled vazio nos três domínios rejeita |
| Hierarquia | camadas int 1–16; 0/negativo/bool/acima do teto rejeitam |

Os exemplos em `exemplos_sinteticos` são rotulados `sintetico` e só
servem para o checker recomputar as invariantes acima; um
`aceito-desenho` não prova presença, não cria ruleset e não sobe
percentual.

## Uso

```sh
python3 lab/swarm/w14-73-landlock14/landlock14_gen.py      # regenera matriz+fixtures
python3 lab/swarm/w14-73-landlock14/landlock14_checker.py  # exit 0 = teto bloqueado ok
python3 -m unittest tests.test_swarm_w14_73_landlock14 -v
```

Checker rejeita vazio, `"false"`, bool-como-int, negativo, presença/
ABI/syscalls alegados, ruleset/policy alegados aplicados, exemplo
sintético divergente do recomputado, gate promovido e contrabando
acentuado (NFKD). Fixtures `fail-*.json` ≥12 cobrem cada classe.

## Limites honestos

- Não lê config do 7.3, `/sys/kernel/security/lsm` nem chama syscall
  Landlock alguma: sem aparelho e sem árvore de build nesta lane,
  qualquer valor de presença/ABI seria invenção — daí o null.
- A tabela ABI 1–6 e o teto de 16 camadas são desenho a revalidar
  contra o kernel 7.3 real quando houver config + prova registrada
  fora desta lane; ABI maior que 6, se existir, entra por revisão do
  desenho, nunca por alegação nesta matriz.
