#!/usr/bin/env python3
"""w1-73-wifi: checker fail-closed do manifesto de port Wi-Fi/BT p/ 7.3.

NAO-FLASHABLE. Offline/HW0: nao toca radio, nao autoriza flash/reboot/
UFS/RF. Julga apenas se um manifesto de progresso e coerente: etapa
reivindicada exige evidencia de TODAS as etapas anteriores (monotonico),
chip desconhecido bloqueia, identificador privado rejeita sem ecoar.

Uso: python3 w1_73_wifi_checker.py   # roda modelo.json + fixtures.json
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# etapa -> {campo: tipo}  tipo: "str" nao-vazia, "true", "int>=0", "num>0",
# "sha256", "iface"
ETAPAS = {
    0: {"chip_connsys": "str", "fonte_primaria": "str"},
    1: {"no_dt_presente": "true", "compat": "str"},
    2: {"clocks_ok": "true", "resets_ok": "true", "reguladores_ok": "true"},
    3: {"firmware_carregado": "true", "firmware_sha256": "sha256"},
    4: {"phy_presente": "true", "iface": "iface"},
    5: {"scan_24ghz": "true", "scan_5ghz": "true", "redes_vistas": "int>=1"},
    6: {"associado": "true", "dhcp_ok": "true", "dns_ok": "true"},
    7: {"throughput_mbps": "num>0", "bt_coexist_ok": "true",
        "desconexoes": "int==0"},
}
NOMES = {0: "inventario", 1: "dt", 2: "power-clocks", 3: "firmware",
         4: "iface-phy", 5: "scan", 6: "assoc-dhcp", 7: "carga-coexist"}
DESCONHECIDO = {"", "desconhecido", "unknown", "tbd", "?", "null", "none",
                "false", "true"}
MAC = re.compile(r"\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
IFACE = re.compile(r"^wlan\d+$")
DOC_IP = ("192.0.2.", "198.51.100.", "203.0.113.")  # RFC 5737


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(k)
            yield from _strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings(v)


def _privacidade(m):
    """Retorna motivo ou None. Nunca ecoa o valor encontrado."""
    for s in _strings(m):
        if MAC.search(s):
            return "mac_ou_bssid_presente"
        if "/ho" "me/" in s or s.startswith("~"):
            return "caminho_privado"
        for ip in IPV4.findall(s):
            if not ip.startswith(DOC_IP):
                return "ip_nao_documentacao"
    ev = m.get("evidencias")
    if isinstance(ev, dict):
        for etapa in ev.values():
            if isinstance(etapa, dict):
                for chave in ("ssid", "bssid", "mac", "bd_addr"):
                    v = etapa.get(chave)
                    if v not in (None, "", "<redacted>"):
                        return "identificador_de_rede"
    return None


def _campo_ok(valor, tipo):
    if tipo == "true":
        return valor is True
    if tipo == "str":
        return (isinstance(valor, str)
                and valor.strip().lower() not in DESCONHECIDO)
    if tipo == "sha256":
        return isinstance(valor, str) and bool(SHA256.match(valor))
    if tipo == "iface":
        return isinstance(valor, str) and bool(IFACE.match(valor))
    if tipo.startswith("int"):
        if isinstance(valor, bool) or not isinstance(valor, int):
            return False
        return valor >= 1 if tipo == "int>=1" else valor == 0
    if tipo == "num>0":
        return (not isinstance(valor, bool)
                and isinstance(valor, (int, float))
                and math.isfinite(valor) and valor > 0)
    return False


def avaliar(m):
    """-> dict(veredito, etapa_reivindicada, pronto_wifi, authorizes, motivos)"""
    def out(veredito, motivos, etapa=None, pronto=False):
        return {"veredito": veredito, "etapa_reivindicada": etapa,
                "pronto_wifi": pronto, "authorizes": False,
                "flashable": False, "motivos": motivos}

    if not isinstance(m, dict) or not m:
        return out("REJECTED_FORMATO", ["manifesto_vazio_ou_nao_dict"])
    if m.get("lane") != "w1-73-wifi" or m.get("kernel") != "7.3" \
            or m.get("device") != "rodin":
        return out("REJECTED_FORMATO", ["lane_kernel_device_divergente"])
    if m.get("flashable") is not False or m.get("authorizes") is not False:
        return out("REJECTED_UNSAFE", ["flashable_ou_authorizes_nao_false"])
    hw, ok = m.get("hardware_executado"), m.get("ok_explicito_deivison")
    if not isinstance(hw, bool) or not isinstance(ok, bool):
        return out("REJECTED_FORMATO", ["hw_ok_nao_bool"])
    if hw and not ok:
        return out("REJECTED_UNSAFE", ["hw_sem_ok_explicito"])
    priv = _privacidade(m)
    if priv:
        return out("REJECTED_PRIVACIDADE", [priv])

    etapa = m.get("etapa_reivindicada")
    if isinstance(etapa, bool) or not isinstance(etapa, int) \
            or etapa not in ETAPAS:
        return out("REJECTED_FORMATO", ["etapa_invalida"])
    if hw is False and etapa >= 4:
        # phy/scan/assoc/carga sao fatos de hardware; offline nao os prova
        return out("FAIL_INCOERENTE", ["etapa_hw_sem_hardware_executado"],
                   etapa)
    ev = m.get("evidencias")
    if not isinstance(ev, dict):
        return out("BLOCKED_EVIDENCIA_AUSENTE", ["evidencias_ausentes"], etapa)

    faltando = []
    for e in range(etapa + 1):
        bloco = ev.get(NOMES[e])
        if not isinstance(bloco, dict):
            faltando.append(NOMES[e])
            continue
        for campo, tipo in ETAPAS[e].items():
            if campo not in bloco or not _campo_ok(bloco[campo], tipo):
                faltando.append(f"{NOMES[e]}.{campo}")
    if faltando:
        # chip desconhecido na etapa 0 e o bloqueio honesto de hoje
        veredito = ("BLOCKED_INVENTARIO" if etapa == 0
                    else "BLOCKED_EVIDENCIA_AUSENTE")
        return out(veredito, [f"faltando:{f}" for f in faltando], etapa)

    if m.get("placar_movido") is not False and etapa < 7:
        return out("FAIL_INCOERENTE", ["placar_movido_sem_etapa7"], etapa)
    if m.get("placar_movido") not in (True, False):
        return out("REJECTED_FORMATO", ["placar_movido_nao_bool"], etapa)
    return out("PASS_OFFLINE", [f"etapa{etapa}_coerente"], etapa,
               pronto=(etapa == 7))


def main():
    modelo = json.loads((HERE / "modelo.json").read_text())
    r = avaliar(modelo)
    print(f"modelo.json: {r['veredito']} motivos={r['motivos']}")
    fixtures = json.loads((HERE / "fixtures.json").read_text())
    falhas = 0
    for fx in fixtures:
        got = avaliar(fx["manifesto"])["veredito"]
        ok = got == fx["esperado"]
        falhas += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {fx['nome']}: {got}")
    print(f"fixtures: {len(fixtures) - falhas}/{len(fixtures)}")
    # modelo honesto de hoje DEVE bloquear (sem driver consys no 7.3);
    # se um dia passar, a doc/placar precisam ser revistos, nao o checker
    if r["veredito"] != "BLOCKED_INVENTARIO":
        print("FAIL modelo deveria ser BLOCKED_INVENTARIO")
        falhas += 1
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
