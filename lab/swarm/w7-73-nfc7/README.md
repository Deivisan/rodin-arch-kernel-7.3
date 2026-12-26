# w7-73-nfc7 — contrato ABI /dev/nq-nci (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false, flashable=false**. Sem push.

`nfc7_check.py <contrato.json>` valida, fail-closed, o contrato
userspace sintético do char device NFC no transplante 6.6→7.3: nó
`/dev/nq-nci` do driver `nxp_i2c` (identidade do 6.6, eSE fora),
permissões/owner, abertura exclusiva, framing de pacote NCI
(cabeçalho 3 bytes, payload ≤255, read inteiro/write atômico,
MT {0,1,2,3}), poll `in`+`err`, ioctls fechados com prefixo
`nfc7_`, mapa condição→errno exato e suspend/wake. Complementa a
w1-73-nfc (descritor do controlador) e a w3-73-nfc3 (sessão NCI) —
não repete nenhuma das duas. Tipos estritos: `bool`≠`int`,
`"false"`≠`false`, chave ausente/desconhecida reprova.

Não afirma fatos do MT6899/rodin além da identidade dada no handoff
(permissões/ioctls/errnos exigem o fonte vendor como fonte primária)
e não autoriza flash, reboot, escrita em UFS, acesso I2C nem merge.

Fixtures: `nfc7_gen_fixtures.py` gera 3 `pass-*` + 37 `fail-*` (uma
violação por arquivo). Testes: `tests/test_swarm_w7_73_nfc7.py`.
Doc: `docs/swarm/w7-73-nfc7.md`.
