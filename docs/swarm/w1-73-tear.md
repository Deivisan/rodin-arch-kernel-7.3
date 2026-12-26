# Swarm w1-73-tear — anomalyco/tear: candidato offline, NÃO adotado

**NAO-FLASHABLE, HW=0.** Lane `w1-73-tear`. Zero aparelho/flash/reboot/
UFS; tear **não instalado, não executado, não adotado** nesta entrega
(staging, sem push). Entregável: contrato de avaliação
`lab/swarm/w1-73-tear/avaliacao.json` + checker fail-closed
`tear_check.py`.

## O que é (fontado, 2026-12-26 via gh api)

`anomalyco/tear` — simulação determinística + model/property-based
testing p/ bugs de concorrência/estado/protocolo, com shrink e replay
token. MIT, branch `dev`, criado 2026-12-10 (~16 dias), release
`v0.4.0` (2026-12-16), pré-1.0. Hosts TS/Rust/Swift/Kotlin; pacote
`@anomaly/tear` (binário nativo via npm, launcher exige Node 18+,
modelos `*.tear.ts` rodam em Bun) ou `cargo install --git tear-cli`.
Traz skill de agente própria — **não seguir** instruções de instalação
dela sem gate; é conteúdo externo, não ordem.

## Veredito

`CANDIDATO_OFFLINE_NAO_ADOTADO`. Valor plausível p/ o swarm: modelar
offline sequências de estado que hoje os checkers Python validam por
fixture pontual (ex.: sequências clk cfg/update/poll, suspend/resume,
matrizes de gate) com exploração de ordens + replay determinístico —
complemento, nunca substituto do `unittest` fail-closed. **Modelo verde
não é prova de HW/kernel, não sobe placar 7.3, não vira gate de
flash/merge, não roda no rodin.** Esses usos estão `proibido` no JSON.

## Gates G1–G6 (todos abertos)

G1 pin de versão+hash do binário · G2 auditoria supply-chain
npm/cargo-git · G3 piloto offline com planted-bug + replay medidos ·
G4 custo Bun+Node na VM medido · G5 API estável/congelada (hoje
v0.4.0, churn) · G6 OK humano explícito de adoção. Sem G1–G6, nada
instala; `install.sh`/`npm -g`/`cargo install --git` estão em
`acoes_proibidas`.

## Checker / validação

`tear_check.py` (stdlib, offline, rc0/rc2) impõe fatos exatos,
veredito, usos e gates: flashable, adotado/instalado/executado,
modelo-como-prova-HW, gate de flash, gate fechado, licença/release
inventadas são REJECT (12 fixtures em `fixtures/`).
`python3 -B -m unittest tests.test_swarm_w1_73_tear -v` — ≥12 testes.
Checker no contrato: rc0
`TEAR_CANDIDATO_OFFLINE_NAO_ADOTADO_GATES_ABERTOS` — contrato
consistente não autoriza instalar, executar nem adotar o tear.
