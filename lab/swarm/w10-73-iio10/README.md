# w10-73-iio10 — desenho IIO buffer/trigger × sensor (7.3, NAO-FLASHABLE, HW=0)

Matriz 6 sensores × 10 facetas de desenho IIO (scan elements/mask,
buffer impl/length/watermark, trigger provider/assignment/state ops,
timestamp-in-scan, scale/offset ABI, enable/poll ordering), tudo
`selected=null`, `scale=null`, SCP ausente travado, `authorizes=false`.
Ver `docs/swarm/w10-73-iio10.md`.

Rodar da raiz da tree:
`python3 lab/swarm/w10-73-iio10/iio10_check.py` e
`python3 -m unittest discover -s tests -p 'test_swarm_w10_73_iio10.py'`.
