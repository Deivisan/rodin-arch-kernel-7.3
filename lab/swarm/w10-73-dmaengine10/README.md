# w10-73-dmaengine10

Desenho APDMA canais/cyclic (audio) vs slave (uart/spi), dmaengine.
NAO-FLASHABLE, HW=0, authorizes=false, IOMMU sem ITS. Valores de HW
(channel_count/fifo/max_burst/index) null sem fonte. Uso:
`python3 dmaengine10_checker.py fixtures/pass-minimo-valores-null.json`
(rc 0 pass, 1 fail, 2 uso). Fixtures sinteticas, nao sao fato do MT6899.
