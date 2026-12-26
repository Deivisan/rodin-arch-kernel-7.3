# w1-73-initramfs — checker initramfs/early boot (NAO-FLASHABLE)

Linux 7.3, rodin/MT6899. **HW=0, authorizes=false, flashable=false**.
Sem push nesta lane (staging isolado).

`check_initramfs.py <manifesto.json> [...]` valida, fail-closed, o
desenho offline do initramfs: builder×init coerentes, formato só
`cpio-newc`, compressão verificada, arquivo gerado (sha256/tamanho/
entradas juntos, tamanho ≥ entradas×110 B) só com builder+compressão
verificados, root só por `PARTUUID=`/`UUID=`/`LABEL=` com fonte
primária (nada de `/dev/*` inventado), módulos
builtin-only/modules-included/modules-missing consistentes com
`modules-load`, switch-root só com root conhecido, 7 componentes e
gates G0–G5 cruzados nos dois sentidos (G5 sempre `blocked`), score
por fórmula (componentes 60 + gates 40), HW=0. Tipos estritos: bool
não passa por int, `"false"` não passa por `false`, chave
ausente/desconhecida reprova, IP/home/segredo/`.pyc` em string
reprova.

`manifest.json` é o estado honesto (tudo unknown/null, só G0 pass,
8% offline). Fixtures `pass-sintetico-*` provam só a lógica, não
fatos do rodin. Isto não gera imagem, não prova boot e não autoriza
flash, reboot, escrita em UFS/GPT nem merge.

Fixtures: 29 (4 `pass-*`, 25 `fail-*`, uma violação por arquivo).
Doc: `docs/swarm/w1-73-initramfs.md`.
Testes: `tests/test_swarm_w1_73_initramfs.py`.
Rodar: `./run.sh` (checker no manifesto+pass, unit tests).
