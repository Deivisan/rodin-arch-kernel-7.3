# w14-73-systemd14 — systemd Arch: units em desenho, rodin-profile/setpriv (referência 6.6), sem enable/boot alegado (BLOCKED)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

**NAO-FLASHABLE, HW=0, verdict BLOCKED, `authorizes=false`, placar
54/190, zero unit instalada, zero enable, zero boot alegado.** Owns
`lab/swarm/w14-73-systemd14/**`, este doc,
`tests/test_swarm_w14_73_systemd14.py`. Kernel 7.3, rodin/MT6899.
Staging local, sem push/flash.

## Eixo

Desenho do systemd do Arch para o rodin: quais units existiriam, em
que targets pendurariam, como `rodin-profile` usaria `setpriv` e o que
seria enable/instalação/boot — tudo como pergunta pinada, não como
fato. Lanes vizinhas tratam cgroup/delegação e pacote Arch; nenhuma
pergunta se a unit desenhada está instalada, habilitada ou se o
sistema sobe até algum target. É esse o eixo, ortogonal a driver/DTS.

## O que está pinado (matriz, tudo `null`/`NAO-ALEGADO`)

- **Units desenho (8)**: `rodin-profile`, `rodin-hardware-quirks`,
  `rodin-network`, `rodin-audio`, `rodin-display`, `rodin-sensors`,
  `rodin-power`, `rodin-firstboot` (todas `.service`, propósito de
  desenho). `desenho_estado=DESENHO-SEM-INSTALACAO-ALEGADA`,
  `enable="NAO-ALEGADO"` — nem `true` (alega habilitada) nem `false`
  (alega desabilitada) passam sem fonte do rootfs — e
  `instalado/wanted_by/exec_start/evidencia_ref` `null`.
- **Targets desenho (8)**: `sysinit`, `basic`, `local-fs`, `network`,
  `network-online`, `multi-user`, `graphical`, `emergency`.
  `alcancado="NAO-ALEGADO"`, ordem `null`: listar target é vocabulário
  de pergunta, não prova de subida nem de ordem no rodin.
- **rodin-profile/setpriv**: só a referência nomeada do 6.6, com
  `transferencia_6_6_para_7_3_permitida=false` e estado
  `REFERENCIA-NAO-TRANSFERIDA`. Comando exato, usuário/grupo alvo,
  capabilities, bounding/ambient set, `no_new_privs`, securebits,
  dumpable e o exec pós-setpriv: 12 células `null`. Sem a fonte
  primária do 6.6 em mãos nesta lane, nenhum parâmetro é copiado de
  memória — copiar seria inventar privilégio.
- **Enable/instalação (7 alegações + 3 células)**: `systemctl enable`,
  preset, symlink em wants/alias, ativação por D-Bus/socket/timer —
  todos `NAO-ALEGADO`; fonte do preset e wants_dir `null`.
- **Boot (8 células)**: `boot="NAO-ALEGADO"`; PID 1, versão do
  systemd, journal, tempo de boot, target final, serviços falhos e
  emergency `null`. Desenho de units não é boot provado.
- **Hardening desenho (8 células)**: `PrivateDevices`,
  `ProtectSystem/Home`, `NoNewPrivileges`, capability bounding set,
  `DeviceAllow` e sandbox testado `null` — hardening desenhado não é
  hardening aplicado.

`null` tem legenda pinada: NAO-PROVADO + sem evidência + comportamento
não afirmado. A `cobertura` é recomputada das estruturas pelo checker;
é contagem de perguntas, não de provas, e não move o placar 54/190.

## Não-transferência (s1–s6), riscos (r1–r6) e travamento

Unit desenhada não prova instalada (s1); instalada não prova enable
(s2); enable/preset desenhado não prova boot 7.3 (s3); setpriv do 6.6
não transfere ao 7.3 (s4); `WantedBy` em desenho não prova symlink
(s5); target de outro SoC/distro não transfere (s6). Riscos: enable
alegado sem symlink some no boot real (r1), capabilities assumidas no
setpriv ampliam privilégio (r2), ordem de target assumida sobe serviço
antes da dependência (r3), boot alegado sem journal confunde desenho
com validação (r6). `travamento`: `flip_permitido`,
`ok_explicito_deivison`, `habilitar_units`, `instalar_units`,
`executar_boot` e `executar_hw` pinados `false`;
`bloco_unico/acao_nomeada/data_ok` `null` — preencher é OK forjado.

## Checker/testes e saída do BLOCKED

`systemd14_check.py` + `systemd14_model.py` + `systemd14_gerador.py`
(stdlib, módulos prefixados `systemd14_`), fail-closed: chaves exatas
em todos os níveis, tipos estritos (`"false"` ≠ `false`, bool ≠ int),
conjuntos canônicos ordenados, células `null` pinadas, enable/boot só
`NAO-ALEGADO`, scan de números fora da allowlist, cobertura
recomputada, chave duplicada/vazio/JSON inválido reprovam e varredura
anti-vazamento. Fixtures: 1 PASS na forma BLOCKED + negativas por eixo
(≥12). Testes:
`python3 -B -m unittest tests/test_swarm_w14_73_systemd14.py -v`
(≥12, scan restrito aos arquivos da lane, sem IP/caminho-home/cache).

Saída do BLOCKED, nesta ordem e só com OK explícito do Deivison
nomeando ação e um único bloco: fonte primária do `rodin-profile`/
setpriv do 6.6 (arquivo e comando exatos) para fechar a referência;
rootfs Arch com as units reais e presets para responder
instalação/enable; só então leitura de journal/boot em hardware já
validado — fora deste inventário e sem flash por esta lane.
