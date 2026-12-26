# Swarm w8-73-checkpatch8 — baseline/ratchet checkpatch 7.3 (offline)

NAO-FLASHABLE. `authorizes=false`, `hw=0` em docs, dados, fixtures,
checker e testes. Nenhum hardware tocado, nenhum flash, nenhuma
escrita em UFS/particao, nenhum push nesta lane (staging).

## Eixo novo vs checkpatch anteriores
Lido `docs/swarm/*checkpatch*` da arvore 7.3: so existe
`w1-73-checkpatch` (fundacao: `checkpatch.pl` ausente, modos nao
provados, supressoes desconhecidas, matriz gate x evidencia toda
`ausente`). Esta lane nao repete isso: o eixo e o **ratchet
anti-regressao** para quando o gate existir — como impedir que a
contagem de achados piore sem inventar uma baseline hoje.

## O que entrega
1. **Baseline ausente** (`baseline-ausente.json`): estado
   `ausente_nao_coletada`, contagens ERROR/WARNING/CHECK `null`,
   `commit_ref`/`coletada_em`/`log_ref` `null`. Zero inventado e
   proibido pelo checker. Schema de fingerprint proposto (sha256 de
   tipo+severidade+path relativo+contexto normalizado; **linha
   absoluta fora**, para drift nao criar/apagar achado), nao vigente.
2. **Politica de ratchet proposta** (`politica-ratchet.json`):
   `vigente=false`, teto de delta 0/0/0 por severidade, melhoria
   (remocao) livre, downgrade de severidade nao e melhoria, renomear
   path sem alias nao reseta fingerprint, baseline so atualiza com
   log + revisao independente, CI nunca auto-atualiza.
3. **Waivers com expiracao** (`waivers-expiracao.json`): nenhum ativo;
   schema obrigatorio (id, fingerprint, path exato, severidade, dono,
   justificativa, `expira_em`), ERROR nao waivavel, prazo maximo
   proposto de 90 dias, glob amplo proibido, expirado o achado volta.

## Checker e testes
Modulos unicos `checkpatch8_fingerprint.py` (validacao de achado:
path relativo limpo, linha int >= 1 sem bool, severidade fechada),
`checkpatch8_ratchet.py` (novos por fingerprint, downgrade, waiver
expirado/orfao/glob/ERROR/prazo, baseline ausente ou sintetica-como-
real, auto-update, contagem declarada divergente, duplicado),
`checkpatch8_model.py` (3 documentos + cross baseline-ausente trava
politica/waivers) e `checkpatch8_checker.py` (CLI, rc 0/1/2).
22 fixtures sinteticas (19 negativas, 3 pass) em `fixtures/`.

```bash
python3 -B lab/swarm/w8-73-checkpatch8/checkpatch8_checker.py
python3 -B -m unittest tests/test_swarm_w8_73_checkpatch8.py -v
```

## Proximos passos (fora desta lane)
So depois de fixar fonte/versao do checkpatch da base 7.3 (w1) e
coletar baseline com log + revisao independente alguma contagem pode
sair de `null` e a politica pode vigorar. Ate la: NO_GO /
NAO-FLASHABLE; ratchet de estilo nunca substitui prova de HW nem o
OK do Deivison para flash.
