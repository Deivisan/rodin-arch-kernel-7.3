# w3-73-nfc3 — checker de sessão NCI (NAO-FLASHABLE)

Linux 7.3, **HW=0, authorizes=false, flashable=false**. Sem push.

`check_nfc3.py <sessao.json>` valida, fail-closed, um plano de sessão
NFC/NCI sintético: ordem canônica das fases (reset→init→routing→
discover→activate→data→deactivate→idle, data⇔activate), discovery
`(tech,mode,bitrate)` coerente por tecnologia, tabela de roteamento
listen-mode (protocol/technology/AID → host/eSE/UICC, prioridade
única, AID exige ISO-DEP, technology exige listen da tech), power
states de tela monotônicos (screen-off sem discovery/host, eSE/UICC
só com rota) e interfaces RF (iso-dep exige poll A/B, nfc-dep exige
poll+listen). Complementa a w1-73-nfc (descritor do controlador).
Tipos estritos: `bool`≠`int`, `"false"`≠`false`, chave
ausente/desconhecida reprova.

Não afirma fatos do MT6899/rodin (chip/NFCEE/AIDs reais exigem
DTS/headers vendor + config do stack como fonte primária) e não
autoriza flash, reboot, escrita em UFS nem merge.

Fixtures: `gen_fixtures.py` gera 3 `pass-*` + `fail-*` (uma violação
por arquivo). Testes: `tests/test_swarm_w3_73_nfc3.py`.
Doc: `docs/swarm/w3-73-nfc3.md`.
