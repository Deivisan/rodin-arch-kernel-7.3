# onda5-connsys

Wi-Fi/BT+GPS connsys 7.3 base `c05b172`, fail-closed, HW0, NAO-FLASHABLE.
Sem WMT, sem firmware load, sem power-on, sem RF.
Parser NMEA puro offline (`nmea.py`) + checker de dupla posse
(`checker.py`: um dono por recurso; wifi/bt so via `connsys_core`).
Fixtures em `matrix.py` (2 pass / 14 fail; `matrix.py` as materializa).
PASS nao autoriza HW.
