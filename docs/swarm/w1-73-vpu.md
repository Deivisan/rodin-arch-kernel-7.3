# w1-73-vpu — VPU/codec (rodin, MT6899, kernel 7.3)

**Veredito: NAO-FLASHABLE.** Lane de desenho offline (w1, fundacional).
Nada executa hardware, autoriza flash/reboot/escrita em UFS/GPT, playback
DL0 ou stream de vídeo, e nenhum codec/bloco é afirmado sem fonte primária.

## O que se sabe e o que não se sabe

- Alvo: POCO X7 Pro (`rodin`, MT6899). Só a identidade do alvo é dada;
  o bloco de vídeo em si está todo `unknown`/`unverified` nesta lane.
- **Não afirmado** (inventar reprova no checker): modelo do bloco,
  existência de encoder/decoder, string `compatible`, driver
  (`undecided` entre `v4l2-m2m` e `vendor-vcodec`), suporte no 7.3,
  firmware (nem a necessidade dele: `not-required-verified` exige fonte),
  perfis de codec, resolução máxima e contagem de instâncias.
- Decode ≠ encode: cada direção é perfil próprio (`codec:decode` /
  `codec:encode`) e exige o bloco correspondente `present-verified`;
  simetria não é fonte. Userspace `undecided` (v4l2/gstreamer x blob);
  v4l2/gstreamer verificado exige driver `v4l2-m2m`.

## Matriz gate × evidência

| Gate | Nome | Estado | Para passar (offline) |
|---|---|---|---|
| G0 | inventory | pass-offline | este doc + manifesto validado |
| G1 | dt-compatible | pending | `compatible` verificado em fonte primária com hash |
| G2 | clocks-power-iommu | pending | clocks, power-domain, iommu-smi, reset verificados (rc=0 + hash) |
| G3 | driver-firmware | blocked | suporte verificado + firmware `present-verified` ou `not-required-verified` |
| G4 | codec-userspace-opp-thermal | pending | userspace + codec verificados + opp-devfreq + thermal |
| G5 | flash-authorization | blocked (sempre) | fora de escopo; OK explícito do Deivison + gates do projeto |

Regras cruzadas: afirmação verificada exige o gate correspondente em
`pass-offline` e vice-versa; gate não pula o anterior; G5 nunca passa.

## Placar

`offline = round(subsistemas_verificados/6 × 60 + gates_G0_G4_pass/5 × 40)`.
Atual: 0/6, 1/5 → **8% offline, 0% HW** (`hw_percent` forçado a 0).

## Checker fail-closed

`lab/swarm/w1-73-vpu/check_vpu.py` (stdlib) valida manifesto e fixtures:
chaves exatas, tipos estritos (`"false"` ≠ `false`, bool ≠ int), SHA-256
64 hex quando presente/obrigatório, `rc`, caminhos relativos sem `..`,
duplicados em compatible/codecs e varredura anti-vazamento (IP, home,
segredo, `.pyc`).

```sh
python3 lab/swarm/w1-73-vpu/check_vpu.py lab/swarm/w1-73-vpu/manifest.json
python3 tests/test_swarm_w1_73_vpu.py
lab/swarm/w1-73-vpu/run.sh
```

Fixtures: 32 (1 pass + 31 fail), cobrindo flashable/autorização/execução,
veredito, campo desconhecido, lane/SoC errados, compatible/bloco/encoder/
codec/resolução/instâncias inventados, encode sem encoder, suporte sem
G3, firmware sem hash/com path/dispensado sem fonte, G5, gate pulado,
subsistema/userspace verificados sem gate/evidência, `rc != 0`, SHA
curto, path absoluto, score inflado/bool/negativo, HW% e travas removidas.

## Próximos passos (fora desta lane, sem flash)

1. Fonte primária: DTS vendor MT6899/rodin (nós de vídeo, clocks, power
   domain, IOMMU/SMI, OPP) e binding/driver upstream candidato no 7.3;
   só então preencher G1/G2 com hashes.
2. Confirmar blocos encoder/decoder e perfis por direção na fonte —
   sem transferir decode→encode nem de outro SoC.
3. Inventariar firmware (necessidade, nome, hash) sem copiar blob
   proprietário para o repo.
