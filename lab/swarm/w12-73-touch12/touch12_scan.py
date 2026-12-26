"""Scan SO da lane w12-73-touch12: tokens perigosos fora de negacao.

Nao varre repo/workspace. Le apenas arquivos sob a raiz da lane dada.
"""
import os
import re

from touch12_compatible import scan_texto

_PERIGOSOS = ("fastboot flash", "fastboot reboot", "/dev/input",
              "/proc/interrupts", "spidev", "authorizes=true",
              "authorizes: true", "executar=true", "hw=1", "hw: 1")


def scan_lane(raiz):
    viol = []
    for dirpath, _dirs, files in os.walk(raiz):
        if "__pycache__" in dirpath:
            continue
        for nome in sorted(files):
            if nome.startswith("fail-") or nome in (
                    "touch12_scan.py", "touch12_compatible.py"):
                continue  # fixtures negativas / definicoes dos padroes
            caminho = os.path.join(dirpath, nome)
            with open(caminho, encoding="utf-8", errors="strict") as fh:
                texto = fh.read()
            for tok in _PERIGOSOS:
                if tok in texto.lower():
                    viol.append(f"{caminho}: token perigoso {tok!r}")
            for v in scan_texto(texto):
                # o proprio modulo de scan contem o padrao como regex
                if nome != "touch12_compatible.py":
                    viol.append(f"{caminho}: {v}")
    return viol
