# w8-73-overlay8 — pilha/composição multi-dtbo: checker fail-closed (7.3, BLOCKED, HW0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS/escrita em
partição dtbo/merge/delete/force-push/escrita no rodin. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (não rodados
nesta lane — declarar PASS de gate aqui é FAIL do checker).

## Eixo novo vs overlay anteriores

Lidos os `docs/swarm/*overlay*` do repo 7.3: só existe o
`w1-73-overlay`, que valida **um** dtbo isolado (cabeçalho FDT,
fragments, `__fixups__`/`__local_fixups__`, proveniência). As lanes
overlay do 6.6 trataram manifesto/elegibilidade/drift/capacidade de
um pacote. Ninguém validou a **composição**: vários dtbo aplicados
em ordem sobre a mesma base — que é como overlay é usado de verdade
e onde os erros são silenciosos:

- símbolo requerido de um overlay que só entra **depois** na ordem
  (ou de ninguém): na aplicação real o fixup não resolve;
- **ciclo** de dependência entre overlays (A precisa de símbolo de
  B, B precisa de símbolo de A): nenhuma ordem resolve;
- dois overlays **fornecendo o mesmo símbolo**, ou fornecendo símbolo
  que já existe na base (sombreamento): resolução ambígua;
- **sobrescrita silenciosa**: dois overlays escrevem a mesma
  propriedade do mesmo caminho e o último vence sem ninguém declarar
  — o overlay "certo" pode estar sendo anulado pelo seguinte;
- `compatible` de um overlay disjunto do da base: ele nem aplica
  naquela base, mas entra na pilha do mesmo jeito.

É um validador da *descrição* da pilha para quando a extração real
chegar. **Não** afirma nenhum dtbo/símbolo/alvo do rodin/MT6899: a
matriz canônica (`lab/swarm/w8-73-overlay8/matriz.json`) é
`NAO_EXTRAIDO` com base/overlays/ordem/proveniência null — null
honesto. As fixtures `COMPOSTA` são sintéticas de forma
(`exemplo,sintetico`), não extração nem medição.

## Travas do topo (fail-closed, sem exceção)

Mesmo uma pilha completa e consistente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível, float em qualquer lugar,
chave JSON duplicada e constante `NaN`/`Infinity` são FAIL.
Schema/lane/kernel divergentes são FAIL.

## Estados

- `NAO_EXTRAIDO` — base/overlays/ordem e proveniência todos null.
  Dado solto aqui é FAIL.
- `COMPOSTA` — tudo presente, com **2..16 overlays** (pilha de 1 é
  a lane w1, não composição; parcial é FAIL).

## Regras de composição (só forma)

- Identidade: `id`, `arquivo_dtbo` (`*.dtbo`) e `sha256` únicos na
  pilha — mesmo dtbo duas vezes (replay dentro da pilha) é FAIL;
  sha de overlay igual ao da base (confusão dtb/dtbo) é FAIL.
- `ordem_aplicacao`: permutação exata dos ids — faltar, sobrar ou
  repetir é FAIL.
- `compatible`: cada overlay compartilha ao menos um compatible com
  a base, senão não aplica nela.
- Símbolos: fornecedor único por símbolo; ninguém fornece símbolo
  já presente na base; ninguém fornece e requer o mesmo símbolo;
  todo símbolo requerido vem da base ou de overlay **anterior** na
  ordem. Ciclo de dependência é detectado no grafo
  (`overlay8_grafo.py`) antes da checagem de posição, com motivo
  próprio.
- Alvos/sobrescrita: conflito = mesma propriedade do mesmo caminho
  absoluto limpo escrita por dois overlays. Todo conflito exige
  declaração em `sobrescreve` do overlay posterior apontando o
  anterior; declaração sem conflito real (fantasma), contra si
  mesmo, contra overlay inexistente ou contra quem entra depois é
  FAIL. Mesmo caminho com propriedades distintas não é conflito.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`), `serie` (`extracao_serie`), `hw66`
(`medicao_hw66` — observado no 6.6, não transfere sozinho para
7.3). `binding` é schema, nunca conteúdo de overlay; `datasheet`
(ausente) e `hw73` (HW=0) não apresentam dado. Método tem de casar
com a fonte e `sha256` é 64 hex minúsculo.

## Fixtures e testes

31 fixtures JSON de 1 linha em `lab/swarm/w8-73-overlay8/fixtures/`
(≥12 exigidas): 4 pass de forma (null honesto; 2 overlays com
dependência de símbolo + base; 3 em cadeia com sobrescrita
declarada; mesmo caminho/propriedades distintas) e 27 fail, um
motivo cada — travas do topo, gate inventado, null com dado,
parcial, pilha de 1, ordem faltando/duplicada/dependência depois,
símbolo não resolvido/dois fornecedores/sombreia base,
auto-dependência, ciclo, sobrescrita silenciosa/fantasma/posterior,
compatible disjunto, sha/arquivo/id duplicados, chave extra, float,
binding como fonte, caminho relativo.

Testes em `tests/test_swarm_w8_73_overlay8.py` (14): matriz
canônica, pass/fail com trecho do motivo, órfãs, CLI (exit 0/1/2),
JSON estrito, mutações fail-closed de travas e de composição,
grafo (ciclo direto/indireto, topologia, conflitos na ordem) e
módulos prefixados `overlay8_`. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w8_73_overlay8 -v` ou
`lab/swarm/w8-73-overlay8/run.sh` para matriz + pass.
