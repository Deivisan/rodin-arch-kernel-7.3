# dt-binding fase B — upstream na árvore pinada (escopo rodin)

NAO-FLASHABLE, HW=0. Base medida: main `0fadc99`, árvore pinada
v7.3.11 `5e357b17` (mesmo PIN do `mini-build.sh`; o script lê o PIN
de lá e reprova divergência).

## O que roda (job `dtbs-upstream`, `scripts/ci/dt-binding-upstream.sh`)

1. Fase A inteira (forma/conjunto/mutantes/cobertura) com o Python
   do venv.
2. Venv com `scripts/ci/requirements-dtbs.txt`: `dtschema==2026.12`
   + `yamllint==1.37.1` e transitivas, versão exata + `--require-hashes`.
   Ferramenta ausente = FAIL, nunca skip. Bump = commit próprio
   re-rodando mutantes.
3. Árvore pinada limpa + overlay (`dt-binding-upstream.py overlay`):
   os 59 bindings de `dt-binding-expected.txt` (conjunto exato em
   disco), defconfig, `mt6899*.dts*`, headers `dt-bindings`
   (clock/pinctrl) e linha do DTB no Makefile mediatek. Colisão com
   arquivo upstream diferente = FAIL (idêntico é registrado).
4. Checkers diretos fail-closed nos 59: `dt-doc-validate`,
   `yamllint` (config upstream) e `dt-check-style`.
5. `make ARCH=arm64 dt_binding_check DT_SCHEMA_FILES=<59>` +
   stamps obrigatórios (`.dt-binding.checked`, `.yamllint.checked`,
   `.dt-style.checked`) + contagem exata de `*.example.dtb` +
   `dt-validate` direto nos examples.
6. `make CHECK_DTBS=y DT_SCHEMA_FILES=<59> mediatek/mt6899-rodin.dtb`
   (só o DTB rodin) + `dt-validate` direto no DTB.
7. Baseline ratchet (`dt-binding-baseline.txt`): violações
   dt-validate de examples+DTB comparadas como conjunto exato —
   nova = FAIL, resolvida sem sair da baseline = FAIL. Warnings do
   `dt-mk-schema` idem (`dt-binding-warnings-allowed.txt`).
8. Mutantes upstream obrigados a falhar nomeando propriedade/schema,
   com restore byte a byte conferido por hash, e baseline exata de
   novo no fim.

## Por que não confiar no rc do make (mascaramento upstream medido)

- `Documentation/devicetree/bindings/Makefile`: `chk_bindings`,
  `yamllint` e `chk_style` terminam em `&& touch stamp || true` —
  erro não derruba o make, só não toca o stamp. Daí checkers
  diretos + stamps obrigatórios.
- `scripts/Makefile.dtbs`: `dt-validate ... || true` e
  `DT_CHECKER_FLAGS=-l $(DT_SCHEMA_FILES)`. Daí `dt-validate`
  direto + baseline ratchet.
- `dt-validate` ignora erros `required`/`unevaluatedProperties` em
  nó `disabled` (todos os nós rodin) e unmatched sem `-m` (com `-l`
  o `generated-compatibles` sai do escopo e o unmatched cala).
  Mutantes desenhados para morder mesmo assim:
  `prop-inventada` (override final `&pio` okay+prop no board DTS),
  `cells-errado` (`#clock-cells=<2>` no topckgen, const violado) e
  `example-quebrado` (compatible do example, `-m` sem `-l`).

## Medido em 2026-12-26 (VM leve, sem build de kernel/PC)

- Antes: `dt-doc-validate` vermelho em 6/26 bindings (items
  min/max redundante, `patternProperties` fixo `^port@0$`,
  `interrupt-parent: true` proibido com `interrupts`, allOf sem
  fechamento no mt6368, `reg` const de lista inválido no
  meta-schema `cell.yaml` do pinctrl); examples com reg 2-cell sem
  wrapper `soc` (reg "too long"); tipos uint32 ausentes virando
  raw bytes (common-id, pad-select/reset-bit, mphy-ver,
  system-coherency/l2-hash-values); audio reg/compatible syscon;
  `mediatek,pad-select` uint32 vs uint32-array upstream (flake de
  decodificação). Correções no patch, sem afrouxar schema: pinctrl
  `reg` vira `items.oneOf` de entradas const por célula (conjunto
  pinado no schema; ordem pinada pelo checker DT/driver existente).
- Depois: doc-validate/yamllint/dt-check-style verdes nos 26;
  `dt-mk-schema` 5741 schemas (~1m35) com 2 warnings duplicados
  conhecidos (allowlist); examples limpos; DTB rodin com 3
  violações na baseline (mt6685 `#interrupt-cells`, rails mt6363
  fora do regex upstream, nodename `spi2@`), cada uma com dono e
  prazo 2027-01-31 no arquivo da baseline.
- Mutantes diretos (cpp+dtc+dt-validate+baseline, sem make):
  os 3 vermelhos nomeando `rodin-mutant-prop`, `#clock-cells` e
  `mt6899-mutant`.
- NÃO provado local: `make dt_binding_check`/`CHECK_DTBS=y` na
  árvore completa (VM leve/sparse; roda no CI do job novo) e verde
  no HEAD pós-integração. Sem crédito de célula/HW por este gate.

## Restante (donos das lanes, não afrouxar)

- Zerar a baseline (3 linhas) e os 2 warnings duplicados até
  2027-01-31; depois baseline vazia vira o estado normal.
- 12 bindings ainda `additionalProperties: false` (exceções da
  fase A, vencem 2027-01-31): trocar por
  `unevaluatedProperties: false` por subsistema.
- Cobertura: nó sem schema passa em silêncio no escopo
  `DT_SCHEMA_FILES`; o número da fase A (cobertura.txt no artifact)
  impede inflar o verde. Ampliar escopo = lane própria com
  baseline nova medida, nunca apagar linha para passar.

## Integracao fase B sobre 251dd3b (59 bindings, dedupe ondas34)

Lanes conectividade/display/inventario/plataforma/providers/upstream
rebaseadas sobre as ondas34 (43 bindings) sem duplicar schema:
conectividade so adiciona leds/aw21024 + pwm/irtx (consys/modem/
nfc/fingerprint/scp/sensorhub ja tinham dono ondas34; status
apertado p/ const disabled nos 6 donos do cluster); display so
dsi/mipi-tx/panel-lcm/touch-spi (camera ja era media/* ondas34,
status apertado idem; fechamento convertido p/ unevaluated);
plataforma so mmc/charge-pumps/charger-onda5/wdt/raiz/mkp em
dirs canonicos reescritos fail-closed (xsphy/mt6375*/cpufreq-
hybrid+fdvfs/dpmaif-resv ja tinham dono; mt6363-regulator e
upstream, sem copia local); providers sem o gpio (filho do
pinctrl ondas34). Ratchet compatibles regenerado: 117 em 1a
posicao, 88 casados, 29 sem schema local (9 upstream + 6
generico + 14 rodin-novo). Baseline/warnings upstream
regenerados sobre o conjunto de 59 no CI. HW=0, NAO-FLASHABLE,
sem credito de celula ate re-auditoria.
