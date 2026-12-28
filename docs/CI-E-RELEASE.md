# CI e release — kernel 7.3 rodin (MT6899)

> **NAO-FLASHABLE.** Hardware **0/190**, `HW=0`. Os workflows abaixo
> provam o estado **offline** do repositório (guardas, testes, patches,
> bindings, compilação e boot em emulador). Nenhum deles prova o
> aparelho, autoriza flash, reboot de teste, troca de slot ou escrita
> em UFS/GPT/partições. Verde no CI nunca é permissão para gravar
> qualquer artefato no telefone.

Fontes consolidadas: os workflows em
[`.github/workflows/`](../.github/workflows/), o
[guia de build](BUILD.md) e a
[nota do QEMU smoke](qemu-smoke-rodin.md).

## Os 7 workflows de CI

São **7 workflows de gate**, em dois níveis (decisão de 27/12/2026).
Todos disparam por `workflow_dispatch` manual; em `push` para a
`main` e `pull_request`, os leves sempre e os pesados conforme o
caminho tocado (seção seguinte); todos rodam em
`ubuntu-24.04` pinado, com permissão somente de leitura
(`contents: read`) e grupo de concorrência próprio por workflow e
ref. Na `main`, um run em andamento **nunca é cancelado** por push
novo: o GitHub mantém um pendente por grupo e pushes agrupados
colapsam no pendente mais novo — ou seja, nem todo commit
intermediário ganha prova própria, e isso é esperado. Em PR e em
dispatch fora da `main`, runs substituídos são cancelados;
dispatch na `main` segue a regra da `main` (não cancela,
enfileira).

Todos são **fail-closed**: nenhum código de retorno é mascarado, não
há passo incondicional que transforme falha em verde, e artefato
ausente reprova o run (`if-no-files-found: error`) nos workflows que
publicam prova fora do log. Os artefatos de prova ficam retidos por
14 dias e carregam SHA, run e tentativa no nome. No `ci-build`, o
upload usa `include-hidden-files: true` restrito à lista exata de
cinco arquivos: o `upload-artifact` v4 exclui arquivo oculto por
padrão e omitiria o `.config` em silêncio (`if-no-files-found: error`
só reprova se **todos** faltarem); o checker de estrutura pinou o
step inteiro em whitelist exata para essa permissão não vazar.

| # | Workflow | Jobs (timeout) | O que o verde prova | O que **não** prova |
|---|---|---|---|---|
| 1 | [`ci-guardas.yml`](../.github/workflows/ci-guardas.yml) | `mini` (5 min) | Higiene e estrutura fail-closed: nada de bytecode, binário ou segredo versionado; os 8 workflows íntegros (permissões exatas, actions pinadas por SHA, timeouts, `pipefail`, triggers sem estreitamento além do filtro aprovado dos pesados, nenhum `if` que pule gate, inventário de jobs/passos, runner pinado, shards 1/2 e 2/2 presentes); checkers plugados executando de verdade (anti-órfão, com ratchet); coerência `disabled`/`okay` da árvore; sintaxe shell e Python de tudo | Não compila a `Image` nem roda a suíte completa de testes |
| 2 | [`ci-testes-a.yml`](../.github/workflows/ci-testes-a.yml) | `testes-a` (7 min) | Metade 1/2 dos testes reais via `scripts/ci/run-lane-tests.sh 1/2`, com `dtc`/`fdtdump` e cross-gcc instalados e conferidos antes — sem isso, teste que depende deles seria pulado em silêncio e o shard ficaria verde sem provar nada | Sozinho, só metade da lista; a cobertura inteira é a união dos dois shards |
| 3 | [`ci-testes-b.yml`](../.github/workflows/ci-testes-b.yml) | `testes-b` (7 min) | Metade 2/2 da mesma lista (`run-lane-tests.sh 2/2`), nas mesmas condições do shard A. A união dos dois cobre a lista única inteira (glob + explícitos, deduplicada); teste explícito ausente reprova **os dois** shards | Idem: só metade da lista |
| 4 | [`ci-apply-check.yml`](../.github/workflows/ci-apply-check.yml) | `apply-check` (12 min) | A série `patches/rodin/` é íntegra e aplicável sobre a base pinada: numeração, `Signed-off-by`, escopo e SHA exigidos; cabeçalho/diffstat de cada patch igual ao diff real; aplicação completa da série; e mapa patch→subsistema fechado nas 21 células de patch (boot-dt, clocks, pinctrl, iommu-smi, display, gpu, touch, audio, modem-ccci, wifi-bt, gps-connsys, camera, sensores, termica-lvts, charger, usb, ufs, suspend, opp-cpufreq, nfc, fingerprint) | Não compila o kernel: o mini-build usa overlay de arquivos, não aplica a série (ver [BUILD.md](BUILD.md)) |
| 5 | [`ci-dtbs.yml`](../.github/workflows/ci-dtbs.yml) | `dtb-real` (10 min), `dtbs-check` (14 min), `dtbs-upstream` (33 min) | Device tree válido em três frentes paralelas: o DTS rodin compila em DTB com `dtc`/`cpp` e passa nos checkers i2c-spi e de providers SPMI; os 84 bindings passam na fase A (forma, conjunto, exceções, mutantes e cobertura, com log e cobertura como artefato); e a fase B roda `dt_binding_check`/`dtbs_check` upstream sobre a árvore pinada, só no `mt6899-rodin.dtb`, com schema pinado por hash, baseline em ratchet e mutantes (logs, DTB e hashes como artefato) | Valida a **descrição** do hardware; não habilita nó nenhum nem prova o aparelho |
| 6 | [`ci-build.yml`](../.github/workflows/ci-build.yml) | `kernel-mini` (38 min) | Compilação real de ponta a ponta: `scripts/ci/mini-build.sh` com clang/lld 18 gera `Image`, `mt6899-rodin.dtb`, `.config` e `System.map` a partir do overlay sobre a árvore upstream pinada; a `Image` recém-compilada sobe no QEMU `virt` com initramfs mínimo até `Run /init` + `RODIN_INITRAMFS_OK`, sem panic; completude e `SHA256SUMS` do artefato são conferidos antes do upload (`rodin-mini-<sha>-<run>-<tentativa>`) | Boot na `virt` não prova console, GIC nem qualquer bloco do MT6899, e muito menos hardware |
| 7 | [`qemu-smoke.yml`](../.github/workflows/qemu-smoke.yml) | `self-test` (3 min) + `qemu` (40 min) | Boot real e estrito da `Image` 7.3 em emulador: primeiro os negativos do script (`--self-test` fail-closed, script ausente reprova); depois mini-build novo, magic do DTB rodin conferida à parte (`d00dfeed`) e boot na machine `virt` com initramfs mínimo exigindo, no log serial da mesma rodada, `Linux version 7.3`, `Run /init`, `RODIN_INITRAMFS_OK`, zero `Kernel panic` e retorno 0 do QEMU (timeout é falha; teto de 60 s). Log serial e hashes viram artefato | O DTB rodin **não** entra no QEMU (GIC/console do MT6899 não existem na `virt`); verde prova a `Image` até o userspace em emulador, nunca hardware, UFS ou flash. Detalhes em [qemu-smoke-rodin.md](qemu-smoke-rodin.md) |

Repare que `ci-build` e `qemu-smoke` compilam a `Image` cada um por
si, de propósito: são workflows independentes, com fila e re-run
próprios, e o build longo não segura as guardas nem o apply-check.
Branch sem PR não roda CI até abrir PR ou disparar
`workflow_dispatch` — `push` só dispara na `main`, para não duplicar
run de branch que já dispara via PR no mesmo commit.

## Dois níveis: leve sempre, pesado por caminho, prova D8 em marco

Push ou PR que só toca documentação/templates (`docs/**`, `*.md` da
raiz, `.github/ISSUE_TEMPLATE/**`, `.github/PULL_REQUEST_TEMPLATE.md`,
`.github/CODEOWNERS`) roda só o nível leve: `ci-guardas`,
`ci-testes-a`, `ci-testes-b` e `ci-apply-check`
(`workflow_dispatch` ignora o filtro de caminho: pesado disparado
na mão roda mesmo em SHA só-docs). Push/PR que toca qualquer outra coisa — kernel, DTS,
defconfig, driver, `patches/`, scripts de build, testes, workflows
ou caminho novo/desconhecido — roda também os pesados `ci-dtbs`,
`ci-build` e `qemu-smoke`: o filtro deles é `'**'` primeiro com
negações só de docs/templates, então o desconhecido roda tudo
(fail-closed) e push misto docs+kernel roda tudo. O `ci-dtbs` entrou
no nível pesado porque prova DTS/bindings (minutos de dtc/schema) e
docs não mudam DTS; quem muda DTS cai no `'**'` e ele roda.

Marco, checkpoint, release e avanço do placar (%) exigem **prova
executada na D8 no mesmo SHA** + re-auditoria célula a célula (seção
seguinte). **CI hosted completo não trava** o avanço da %: os 7
workflows hosted rodam como confirmação assíncrona; se um hosted
divergir (vermelho no mesmo SHA), a célula creditada volta a
parcial/não até a divergência ser resolvida — placar que não
reproduz desce. Verde só do nível leve, sem prova D8 cobrindo a
célula, nunca credita célula nem fecha marco.

## `kernel-modal`: manual (`workflow_dispatch`), fora do gate

Existe um oitavo workflow,
[`kernel-modal.yml`](../.github/workflows/kernel-modal.yml), de build
em runner externo. Ele é **manual**: somente
`workflow_dispatch`, não dispara em `push` nem em PR, não está
pausado/desabilitado no GitHub Actions, e
**não faz parte dos 7 workflows de gate**. Por ora, a prova oficial é
só o GitHub CI da tabela acima.

Consequência prática: verde ou vermelho do `kernel-modal` não fecha
nem quebra marco nenhum, e nenhum resultado dele substitui um dos 7.
Se um dia ele passar a ser usado como prova, isso precisa ser registrado aqui
antes de qualquer número passar a depender dele.

## Marco fecha com prova executada na D8 no mesmo SHA

Um marco (checkpoint, placar, release) está provado quando a
**prova executada na D8** cobre as células creditadas **no mesmo
SHA** da `main`, com log e hashes registrados, e a re-auditoria
célula a célula confirma o número. A prova D8 é o equivalente
executado dos gates: mini-build (`Image`+DTB), dtbs/`dtc`, suíte de
testes/checkers e QEMU smoke, conforme a célula — rodados na D8
(runner self-hosted `deivibuild-d8`, só `workflow_dispatch`/push na
`main`, nunca PR de fork; ver
[self-hosted x fork](self-hosted-fork-seguranca.md)) ou, sem runner,
pelo mesmo comando registrado em log no SHA auditado.

- Não some provas de SHAs diferentes: mini-build num commit e QEMU
  no seguinte não provam nenhum dos dois estados por inteiro.
- Prova pendente, cancelada, pulada ou só citada em documento
  **não é verde**. O marco é o SHA que efetivamente rodou a prova
  na D8, não o que você pretendia.
- Re-run vale para o mesmo SHA (por exemplo, falha de
  infraestrutura). Push de correção gera SHA novo e exige prova D8
  nova naquele SHA, do zero.
- **CI hosted completo não trava** o avanço da %: os 7 workflows
  hosted (`ci-guardas`, `ci-testes-a`, `ci-testes-b`,
  `ci-apply-check`, `ci-dtbs`, `ci-build`, `qemu-smoke`) seguem
  rodando como confirmação assíncrona. Hosted vermelho no mesmo SHA
  é divergência: rebaixa a célula até resolver, nunca é ignorado.
- Hardware segue **0/190** (`HW=0`, NAO-FLASHABLE): prova D8 é
  offline e não credita hardware. Checker desta regra:
  `python3 scripts/check-rodin-guardrail-d8.py` (fail-closed).

## Checkpoint 28/12/2026 (release)

O marco fechado em 28/12/2026 está publicado como release
(prerelease). A release/tag `checkpoint-2026-12-27` não existe mais
(substituída pela de 28/12; links antigos para ela dão 404):

- **Tag:** `checkpoint-2026-12-28` — "Checkpoint 28/12/2026"
  ([página da release](https://github.com/Deivisan/rodin-arch-kernel-7.3/releases/tag/checkpoint-2026-12-28))
- **Commit provado:** `7ad134b`, com CI 7/7 verde nesse mesmo SHA
- **Placar:** offline auditado de **85,26% @04c4667 (162/190 @04c4667)**,
  com transferência @7ad134b pendente de re-auditoria registrada;
  hardware **0/190** (`HW=0`) — **NAO-FLASHABLE, não flashar**
- **Arquivos da release:**

  | Arquivo | O que é |
  |---|---|
  | `Image-7.3-rodin-7ad134b` | `Image` arm64 compilada no checkpoint |
  | `mt6899-rodin.dtb` | DTB do rodin/MT6899 do mesmo build |
  | `System.map-7.3-rodin-7ad134b` | Mapa de símbolos correspondente |
  | `SHA256SUMS` | Hashes SHA-256 para conferir os arquivos baixados |

A release é um **registro auditável do estado offline**, não um
pacote de instalação: não é `boot.img`, não é flashável e não deve
ser gravada no aparelho. Quem baixar deve conferir os hashes contra
o `SHA256SUMS` antes de qualquer análise — e parar na análise.

Atenção ao escopo do número: o placar 85,26% @04c4667 vale para o
SHA `04c4667`; o 7/7 já foi repetido em `7ad134b`, mas a
transferência do placar exige re-auditoria registrada. Commits
posteriores na `main` não herdam automaticamente nem o placar nem a
prova; cada novo marco exige re-auditoria e prova executada na D8
no seu próprio SHA, pela regra da seção anterior — CI hosted
completo não trava esse avanço, mas divergência hosted no mesmo
SHA rebaixa a célula. Para
reproduzir o build localmente, siga o [BUILD.md](BUILD.md): clonar só
este repositório compila do começo ao fim (a primeira compilação
baixa a árvore upstream pinada), e o resultado continua sendo prova
offline, nunca artefato para o telefone.

## Como ler uma falha de CI

1. **Identifique workflow, job e passo.** A falha mora num dos 7
   workflows, num job e num passo nomeado. Abra o log daquele passo
   (`gh run view <id> --log-failed`) e procure a linha `FAIL:` — as
   guardas e os checkers nomeiam o que reprovou (arquivo, patch,
   subsistema, binding ou marcador ausente). Corrija a causa nomeada,
   não o sintoma.
2. **Distinga mutação esperada de mutação que passou.** Vários
   workflows provam que o checker não é enfeite: eles adulteram uma
   cópia (diffstat alterado, patch primário removido, binding
   quebrado) e exigem que o checker reprove. `PASS mutacao ...
   reprovou como esperado` é o comportamento certo. Já `FAIL:
   mutacao ... passou (checker no-op)` significa que o checker
   parou de enxergar o problema — a correção é no checker, não no
   dado adulterado.
3. **Separe infraestrutura de regressão.** Falha de rede/`apt`,
   timeout de instalação ou runner indisponível não é regressão do
   código: os shards de testes já instalam com retries e timeout
   justamente por isso. Nesses casos, re-run **do mesmo SHA** é o
   caminho. Se o log mostra `FAIL:` de guarda, teste, patch, binding
   ou compilação, é regressão de verdade: corrija, faça push e
   aguarde o 7/7 do SHA novo.
4. **Leia cada workflow pelo que ele prova** (tabela acima):
   - `ci-guardas`: estrutura/higiene — algo foi versionado que não
     devia, um workflow foi enfraquecido ou um checker ficou órfão.
   - `ci-testes-a`/`b`: teste real falhando num dos shards; se os
     dois reprovam juntos, suspeite de teste explícito ausente da
     lista.
   - `ci-apply-check`: a série de patches não aplica ou o mapa
     patch→subsistema abriu buraco; o log nomeia o patch/célula.
   - `ci-dtbs`: DTS não compila, binding fora da forma ou violação
     nova acima da baseline; o artefato traz log, cobertura e, na
     fase B, os logs upstream completos.
   - `ci-build`: compilação, smoke da `Image` ou completude do
     artefato; artefato ausente/vazio reprova por desenho.
   - `qemu-smoke`: `self-test` vermelho é o script; `qemu` vermelho
     é boot — confira no log serial qual marcador faltou
     (`Linux version 7.3`, `Run /init`, `RODIN_INITRAMFS_OK`) ou se
     houve `Kernel panic`/timeout. Lembre que o DTB rodin não roda
     no QEMU: falha de GIC/console do MT6899 não aparece aqui.
5. **Nunca "conserte" enfraquecendo o gate.** Nada de
   `continue-on-error`, `|| true`, `if` que pula passo, trigger
   estreitado ou checker afrouxado para voltar ao verde: o
   `ci-guardas` reprova exatamente essas saídas, e verde assim não
   provaria nada. Gate vermelho com causa nomeada é o sistema
   funcionando.
6. **Feche o ciclo no mesmo SHA.** Depois da correção, o marco só
   volta a existir com os 7 verdes no novo commit. Um workflow
   verde isolado é progresso, não prova de marco.
