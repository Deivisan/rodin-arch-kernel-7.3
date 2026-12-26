# w1-73-overlay — DT overlay/dtbo: checker fail-closed (7.3, BLOCKED, HW0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS/escrita em
partição dtbo/merge/delete/force-push/escrita no rodin. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (não rodados
nesta lane — declarar PASS de gate aqui é FAIL do checker).

## O que é e o que não é

É um validador da *descrição* de um overlay (dtbo) para quando a
extração real chegar: cabeçalho FDT, fragments, fixups e
proveniência têm de fechar ou o documento é rejeitado. **Não**
afirma nenhum dtbo/fragment/compatible do rodin: a matriz canônica
(`lab/swarm/w1-73-overlay/matriz.json`) é `NAO_EXTRAIDO` com todos
os campos null e sem proveniência — null honesto. As fixtures
`EXTRAIDO` são sintéticas de forma (`exemplo,sintetico`), não
extração nem medição.

## Travas do topo (fail-closed, sem exceção)

Mesmo um documento completo e consistente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível, float em qualquer lugar,
bool onde vai int, chave JSON duplicada e constante
`NaN`/`Infinity` são FAIL. Schema/lane/kernel divergentes são FAIL.

## Estados

- `NAO_EXTRAIDO` — arquivo/base/compatible/fdt/fragments/fixups/
  local_fixups e proveniência todos null. Dado solto aqui é FAIL.
- `EXTRAIDO` — tudo presente (parcial é FAIL nesta lane; fusão/
  quorum de extrações é das lanes overlay posteriores).

## Forma e aritmética exata (só forma)

- Arquivos: overlay `*.dtbo`, base `*.dtb` com sha256 (64 hex
  minúsculo), nomes-base distintos (confusão dtb/dtbo é FAIL).
- `compatible`: 1..16, únicos, formato `vendor,modelo` minúsculo.
- FDT: magic `d00dfeed`, version/last_comp `17/16`, totalsize
  40..16 MiB (teto é sanidade do checker, não dado real); regiões
  struct/strings com offset ≥40, alinhadas a 4, dentro do
  totalsize e sem sobreposição.
- Fragments: 1..64, ids `fragment@0..N-1` em sequência; exatamente
  um de `target_path` (absoluto limpo: sem `//`, `..` ou `/` final)
  ou `target_label` (único); phandle 1..`0xffffff00` único entre
  fragments; `tamanho_bytes` múltiplo de 4; nós 1..128 únicos;
  soma dos fragments ≤ `size_dt_struct`.
- `__fixups__`: célula (fragment, offset alinhado, offset+4 dentro
  do fragment) única; símbolo válido; fixup de um `target_label`
  aponta para o fragment dono do label, e todo `target_label` tem
  fixup. `__local_fixups__`: mesma célula, sem colidir com fixup
  nem com outro local — uma célula, um dono.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`), `serie` (`extracao_serie`), `hw66`
(`medicao_hw66` — observado no 6.6, não transfere sozinho para
7.3). `binding` é schema, nunca conteúdo de overlay; `datasheet`
(ausente) e `hw73` (HW=0) não apresentam dado. Método tem de casar
com a fonte e `sha256` é 64 hex minúsculo.

## Fixtures e testes

32 fixtures JSON de 1 linha em `lab/swarm/w1-73-overlay/fixtures/`
(≥12 exigidas): 4 pass de forma (null honesto; 1 fragment por
target_path; 2 fragments com label+fixups+local via série; raiz
`/` via hw66) e 28 fail, um motivo cada — travas do topo, gate
inventado, null com dado, parcial, chave extra, float, magic/
versão FDT, região estourando totalsize, desalinhamento, fragment
fora de sequência, target duplo/nenhum/relativo, phandle
duplicado, fixup fora do fragment/fragment errado/label sem
fixup, célula fixup×local, compatible inválido, dtbo sem
extensão, soma > struct, binding como fonte, sha inválido, base
com mesmo nome.

Testes em `tests/test_swarm_w1_73_overlay.py`: matriz canônica,
pass/fail com trecho do motivo, contagem e órfãs, CLI (exit
0/1/2), mutações fail-closed em memória e JSON estrito. Rodar da
raiz da árvore: `python3 -m unittest tests.test_swarm_w1_73_overlay -v`
ou `lab/swarm/w1-73-overlay/run.sh` para matriz + pass.
