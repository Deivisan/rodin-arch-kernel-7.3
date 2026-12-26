# Swarm w15-73-fanotify15 — fanotify/inotify desenho 7.3 (offline)

NAO-FLASHABLE. Veredito: `NO_GO_FANOTIFY15`, `authorizes_flash=false`,
`authorizes_probe=false`, `authorizes_write=false`, `flashable=false`,
`prova_hw=0`, `watcher_alegado=false`, `presenca_alegada=false` em
docs, fixtures, checker e testes. Nenhum hardware tocado, nenhum
flash/reboot, nenhuma escrita em UFS/GPT/partição, nenhum push nesta
lane (staging local).

## Eixo novo
Não há lane anterior de fanotify/inotify na 7.3 (`docs/swarm/*fanotify*`,
`*inotify*` e `*notify*` vazios; `w9-73-watchdog9` é watchdog de
hardware, outro eixo). Esta lane modela **fanotify/inotify como matriz
+ desenho de ciclo de watcher, com presença `null` e nenhum watcher
alegado**: nenhuma config (FANOTIFY, INOTIFY_USER, DNOTIFY, permissões
de acesso do fanotify), watcher, mark, grupo, instância, fd, limite
sysctl ou evento é afirmado para o rodin/MT6899. Desenhar ≠ habilitar
≠ vigiar.

## O que entrega
1. **Matriz** (`matriz.json`): 4 linhas de taxonomia genérica —
   `fsnotify_backend` (infra comum), `fanotify`
   (mount/filesystem/inode, único com desenho de permissão síncrona
   allow/deny), `inotify` (inode/diretório/arquivo, sem permissão) e
   `dnotify` (diretório legado, sem permissão). Todas com
   `presente_rodin=null`, `provado_rodin=false`, `watchers_rodin=null`,
   `marks_rodin=null`; as 4 configs `*_rodin=null` (nem `true` nem
   `false` — desconhecidas sem defconfig primário conferido).
2. **Desenho de watcher** (`desenho-watcher.json`): etapas em ordem
   obrigatória — definir escopo/eventos → verificar config/presença →
   criar grupo/instância → adicionar marks → ler eventos sem bloquear
   indefinido → responder permissão se aplicável → tratar overflow da
   fila → remover marks e fechar. Tudo não executado no aparelho:
   `watcher_criado_rodin=false`, `marks_adicionados_rodin=false`,
   grupo/instância/fd/escopo/eventos `null`,
   `resposta_permissao_padrao=null` (allow por padrão nunca inventado —
   permissão mal respondida trava ou libera acesso) e
   `timeout_permissao_ms=null`.
3. **Limites** (`limites.json`): 5 limites genéricos de desenho
   (watches/instances/queued_events do inotify, groups/marks do
   fanotify), todos com `valor_rodin=null`, `fonte_rodin=null`,
   `ajustado_rodin=false` — inventar ou "ler" sysctl do aparelho é
   proibido. `overflow_silencioso_permitido=false` e
   `perda_evento_sem_registro_permitida=false`: fila cheia (overflow)
   é evento a tratar/registrar, nunca perda silenciosa.
4. **Proibições** (`proibicoes.json`): 14 bloqueadas — alegar config
   sem defconfig, alegar watcher ativo sem prova, criar watcher ou
   adicionar mark no aparelho sem autorização, responder permissão
   allow por padrão, bloquear acesso via permissão sem desenho,
   inventar/aumentar limite sysctl sem medição, ignorar overflow,
   dnotify como principal, confundir inotify com permissão, vigiar
   diretório privado sem autorização, ler eventos do aparelho sem
   prova e desabilitar notify existente sem prova.

## Checker e testes
Módulos únicos prefixados `fanotify15_` (`fanotify15_modelo.py`,
`fanotify15_checker.py`). Checker fail-closed multi-doc (4 docs):
chaves exatas, bools estritos (`0`/`"false"` não passam;
`prova_hw=false` não é `0`; fd `true` não é fd), ordem/conjunto
exatos de mecanismos/etapas/limites/proibições, presença/config/
limites conferidos como `null`, `pode_criar_watcher` só `true` com
presença provada **e** autorização explícita (ambas `false` aqui),
cross-checks (matriz exige proibição de alegar watcher/config; desenho
exige proibição de criar watcher; limites exigem proibição de overflow
e de inventar limite) e anti-contrabando em texto livre (alegação de
watcher/presença/uso real). Saída sempre `authorizes_*=false`,
`watcher_alegado=false`, `presenca_alegada=false`,
`pode_criar_watcher=false`; rc 0=PASS_NO_GO, 1=FAIL, 2=erro.
Fixtures negativas em `fixtures/`, todas FAIL com o código esperado.

```bash
python3 -B lab/swarm/w15-73-fanotify15/fanotify15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_fanotify15.py -v
```

## Próximos passos (fora desta lane)
Só com fonte primária (defconfig/DTS/headers vendor do MT6899) alguma
config pode sair de `null`, e só com autorização explícita do Deivison
+ janela de medição algum watcher pode ser criado ou limite lido —
resposta de permissão e timeout derivam desse desenho aprovado, nunca
o contrário. Executar qualquer ação proibida exige autorização
explícita do Deivison.
