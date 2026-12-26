# w8-73-led8 — escala de brilho LED 7.3 (offline, NAO-FLASHABLE)

Ver `docs/swarm/w8-73-led8.md`. Checker fail-closed, `prova_hw=0`,
`authorizes_*=false`; sem escrita sysfs, sem flash, sem push.

```bash
python3 -B led8_check.py
python3 -B led8_check.py --fixture fixtures/autoriza-sysfs-write.json  # rc 1
```
