# w15-73-keyring15 — kernel keyring: tipos, keyrings e confiança (desenho)

Kernel 7.3, rodin/MT6899. **NAO-FLASHABLE**, veredito
`NO_GO_KEYRING15`, `prova_hw=0`, `authorizes=false` (flash/probe/write
também `false`). Lane offline de desenho; nada aqui autoriza flash,
probe, escrita ou ativação de keyring no aparelho.

## Eixo

- **Tipos/keyrings**: taxonomia genérica do subsistema (user, logon,
  big_key, asymmetric, trusted, encrypted, dns_resolver,
  request_key_auth, keyring/persistent e keyrings de confiança
  system/secondary/blacklist/platform/machine, notificações).
  Presença no rodin é **`null` honesto** e o valor da config
  candidata (CONFIG_KEYS e afins) também é `null`: sem prova em
  hardware não se afirma presente **nem ausente**, nem `=y`/`=n`.
- **Sem chave/cert alegado**: `chave_real_presente=false`,
  `certificado_presente=false`, material/serial sempre `null`.
  Nenhuma chave ou certificado real (nem de exemplo) em doc, fixture
  ou texto livre — hex longo em notas reprova.
- **Matriz tipo×keyring**: tipo × keyring candidato (session,
  user-session, user, persistent, secondary-trusted, blacklist,
  platform) com uso candidato de desenho. Nenhum tipo ou keyring
  selecionado para o rodin (`null`).
- **Ciclo de vida (desenho)**: criação via userspace, permissões de
  possessor, quota/limites a validar, expiração/revogação,
  invalidação/coleta, sem acesso silencioso. Quotas 200/1000 só como
  candidatas, nenhuma selecionada; sem chave, sem serial, não
  habilitado.
- **Confiança (desenho)**: certificado fora do repo, nenhuma cadeia
  alegada, blacklist apenas desenho, revogação a validar, assinatura
  de módulo não alegada, falha fechada sem confiança. Sem
  certificado, sem chave confiável, sem keyring de confiança
  afirmado, não habilitado.

## Fail-closed

Checker multi-doc (`keyring15_checker.py`) sobre os JSON gerados por
`keyring15_gen.py` a partir de `keyring15_modelo.py`. Reprova: vazio,
`"false"` como string, bool-como-int, negativo, `authorizes!=false`,
`prova_hw!=0`, presença/config afirmadas (true, false ou `y`),
chave/cert/material/serial não-`null`, tipo/keyring/quota
selecionados, keyring habilitado, acesso sem permissão, assinatura
alegada, proibição desbloqueada/removida, campo extra/ausente e
contrabando em notas. 35 fixtures negativas em `fixtures/`, todas
FAIL com código esperado.

## Como rodar

```bash
python3 -B lab/swarm/w15-73-keyring15/keyring15_gen.py --check
python3 -B lab/swarm/w15-73-keyring15/keyring15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_keyring15.py -v
```

PASS aqui significa apenas desenho coerente e ainda NO_GO — não é
prova de presença de keyring, de chave/certificado ou de confiança
funcional no rodin.
