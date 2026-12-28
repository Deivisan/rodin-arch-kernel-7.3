# w14-73-seccomp14 — seccomp: presença null, filtro desenhado, nenhum aplicado (kernel 7.3 rodin)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, `authorizes=false`, placar 54/190.** G0–G5:
**nenhum cumprido**. Sem push/flash/reboot/UFS nesta lane. Eixo:
desenho de seccomp — presença de `CONFIG_SECCOMP` /
`CONFIG_SECCOMP_FILTER`, modo e filtro são `null` honestos; **nenhum
filtro é alegado aplicado ou carregado**.

## O que esta lane desenha (não mede)

| Pergunta | Regra fail-closed |
|---|---|
| Presença | config, `seccomp(2)`, `prctl(PR_SET_SECCOMP)`, `PR_SET_NO_NEW_PRIVS`, TSYNC, ações `RET_*` e `/proc/self/status:Seccomp`: `compilado/presente/aplicado/modo/filtro_sha256/carga_rc/prova` = `null` para todo item |
| Ação padrão | proposta `errno` (`SECCOMP_RET_ERRNO`); default `allow` é fail-open e **rejeitado sempre**; `kill-process`/`kill-thread`/`trap` são enforcing, `log` é só auditoria |
| Allowlist | daemon genérico sem `ioctl`/`openat`/`socket` (quem precisa declara fora da lane); duplicada, desconhecida ou perigosa (`mount`, `init_module`, `kexec_load`, `bpf`, `ptrace`, `io_uring_setup`…) reprova |
| Arch-check | programa BPF tem de conferir a arquitetura (`AUDIT_ARCH_AARCH64`, alvo `aarch64`) antes do nr da syscall — sem isso, rejeitado |
| `no_new_privs` | obrigatório no desenho (sem ele, carregar filtro pede `CAP_SYS_ADMIN`); ausência reprova |
| Gate log → enforcing | ≥7 dias em `RET_LOG` + `programa_sha256` válido + carga `rc==0` (bool/negativo/`rc!=0` rejeitam) + log sem negação crítica; `transicao_autorizada=false`, `aplicado=false`, `medido=false` |
| Null honesto | `modo_medido=null`, `config_medido=null` — sem config/log/proc do 7.3 nesta lane, nada é inventado |

Notas de desenho: modo strict (`SECCOMP_MODE_STRICT`, só
read/write/exit/sigreturn) não é proposto para daemon nenhum aqui;
`RET_USER_NOTIF` exige supervisor e fica como lacuna, não como plano;
TSYNC sincroniza threads mas falha se algum filtro existente divergir
— por isso presença/modo seguem `null` até haver prova. Os exemplos
em `exemplos_sinteticos` são rotulados `sintetico` e só servem para o
checker recomputar allowlist/ação/gate; não sobem percentual.

## Uso

```sh
python3 lab/swarm/w14-73-seccomp14/seccomp14_gen.py      # regenera matriz+fixtures
python3 lab/swarm/w14-73-seccomp14/seccomp14_checker.py  # exit 0 = teto bloqueado ok
python3 -m unittest tests.test_swarm_w14_73_seccomp14 -v
```

Checker rejeita vazio, `"false"`, bool-como-int, negativo, sha256
malformado, `rc!=0`, presença/modo/filtro alegados, default `allow`,
syscall perigosa aceita, sem arch-check/`no_new_privs`, gate promovido
e contrabando acentuado (NFKD). Fixtures `fail-*.json` ≥12 cobrem cada
classe.

## Limites honestos

- Não lê config real, `/proc/self/status` nem logs de auditoria: sem
  aparelho e sem árvore de build nesta lane, qualquer valor seria
  invenção.
- A allowlist, os 7 dias de log e a ação `errno` são desenho a validar
  por serviço quando houver config 7.3 + boot registrado fora desta
  lane. Nada aqui autoriza carregar filtro em processo algum.
