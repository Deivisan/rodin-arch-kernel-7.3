# w9-73-mediac9 — media-controller: grafo de entidades/links (kernel 7.3 rodin)

**NAO-FLASHABLE, HW=0, `authorizes=false`.** Sem push/flash/reboot/UFS
nesta entrega (staging). Teto do checker:
`bloqueado-sem-media-device-nao-flashable`; `pipeline_alegado=false`
sempre — pipeline nunca é alegado nesta lane.

## Eixo novo

Lidas antes: `w1-73-cam` (grafo pipeline esperado, B1–B6), `w5-73-cam5`
(modos CSI-2/PHY/formatos) e `w6-73-cam6` (buffers/DMA/IOMMU/fences);
não há lane `*media*` anterior. O objeto aqui é outro: a **topologia
que o media-controller expõe ao userspace** — entidades, pads, links e
interfaces de devnode (`MEDIA_IOC_G_TOPOLOGY`, `media-ctl`). Desenho de
aresta em JSON não é link do kernel: link só existe entre entidades
registradas, e nenhuma está.

## Grafo (desenho, nada registrado)

| Entidade | Tipo | Status | entity_id/função MC/pads |
|---|---|---|---|
| imx882-wide (IMX882) | sensor | `disabled` | `null` |
| ov20b-front (OV20B) | sensor | `disabled` | `null` |
| sc820cs-ultrawide (SC820CS) | sensor | `disabled` | `null` |
| seninf | receptor-csi | `ausente-upstream` | `null` |
| camsys-isp | processador | `ausente-upstream` | `null` |
| ccu | processador | `ausente-upstream` | `null` |

Sensores são as âncoras de w1 (wide com pai I2C não fixado, B1 aberto —
não fechado aqui); seninf/camsys/CCU mt6899 seguem ausentes upstream
(B4/B3). Os 5 links do desenho (3 sensores→seninf, seninf→camsys-isp,
camsys-isp→ccu) têm `source_pad`/`sink_pad`/`flags=null`,
`habilitado=false`, `verificado=false`: sem entidades não há
`MEDIA_LNK_FL_ENABLED`/`IMMUTABLE` a alegar. Interfaces `media`,
`v4l-video` e `v4l-subdev`: `presente=false`,
`devnode`/`major`/`minor=null` — o `mtk-mml-m2m` medido no 6.6 não é
media device de câmera e não ganha interface neste grafo.

## Uso

```sh
python3 lab/swarm/w9-73-mediac9/mediac9_gen.py      # regenera grafo+fixtures
python3 lab/swarm/w9-73-mediac9/mediac9_checker.py  # exit 0 = teto bloqueado ok
python3 -m unittest tests.test_swarm_w9_73_mediac9 -v
```

Fixtures `fail-*.json` (≥12) cobrem autorização contrabandeada
(`true`/`"false"`/0/bool-como-int), pipeline/media device alegados,
sensor `okay`/trocado, entity_id/função/pads inventados, entidade
registrada, seninf presente, link habilitado/verificado/com
flags/pad inventados, interface presente, devnode/major inventados,
contrabando acentuado (NFKD) e campo extra.

## Limites honestos

- Nada foi lido de `/dev`, `media-ctl` ou hardware: entidades e links
  são o desenho ancorado em w1, marcados `medido=false`.
- Grafo consistente não é evidência de hardware nem autoriza
  energizar, bind, habilitar link ou captura (`acoes_agora=[]`,
  `aplicado=false`).
