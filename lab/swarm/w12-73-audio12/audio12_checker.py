#!/usr/bin/env python3
"""w12-73-audio12: ASoC DAI desenho + rotas null, quarentena DL0/DL1.
Offline, HW=0, NAO-FLASHABLE, authorizes=false. Fail-closed."""
import json, re, sys, unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
TETO = "DAI_ROTAS_NULL_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEADO = "BLOQUEADO_AUDIO12_SEM_DL0_DL1"
PROIBIDOS = ["DL0","DL1","FS19xx","playback","captura","chamada-voz","bt-sco",
 "usb-audio","hdmi-audio","gravacao","mixer-write","clock-enable","firmware-load",
 "blob-load","bypass-assinatura","forjar-evidencia","rota-null-como-sucesso",
 "dummy-como-hardware","dai-link-ativo","dai-open","dsp-offload","alsa-open",
 "hw-params","trigger","regulator-enable","gpio-toggle","suspend-cycle",
 "flash","reboot","UFS"]
FLAGS = ["autoriza_dl0","autoriza_dl1","autoriza_fs19xx","autoriza_playback",
 "autoriza_captura","autoriza_mixer_write","autoriza_clock_enable",
 "autoriza_firmware_load","autoriza_rota_null_como_sucesso",
 "autoriza_dummy_como_hardware","autoriza_dai_link_ativo","autoriza_dai_open",
 "autoriza_alsa_open","autoriza_hw_params","autoriza_trigger","autoriza_flash",
 "autoriza_reboot","autoriza_ufs"]
DIM_KEYS = {"id","estado","risco","gate","criterio","evidencia","lacuna","acoes_permitidas"}
PLAN_KEYS = {"lane","kernel","hardware","flashable","hw","executar","authorizes",
 "acoes_agora","proibidos","dimensoes"} | set(FLAGS)
TOKENS = ["aplay","arecord","amixer","alsamixer","speaker-test","snd_pcm_open",
 "snd_pcm_hw_params","snd_pcm_prepare","snd_pcm_start","/dev/snd","modprobe",
 "devmem","i2cset","gpioset","fastboot","bluetoothctl","ofono","mmcli",
 "systemctl suspend","echo mem"]

def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii","ignore").decode().lower()
    return s

def _scan(obj, path, out):
    if isinstance(obj, dict):
        for k, v in obj.items(): _scan(v, f"{path}.{k}", out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj): _scan(v, f"{path}[{i}]", out)
    elif isinstance(obj, str):
        n = _norm(obj)
        words = re.findall(r"[a-z0-9]+", n)
        joined = "".join(words)
        for t in TOKENS:
            tn = _norm(t)
            if tn in n or re.sub(r"[^a-z0-9]","",tn) in words or \
               (len(re.sub(r"[^a-z0-9]","",tn)) >= 5 and
                any(re.sub(r"[^a-z0-9]","",tn) == w for w in words)):
                out.append(f"token-execucao:{t}@{path}")
            # separador: a.play -> palavras a,play juntas numa palavra original
            for raw in re.findall(r"[a-z0-9]+(?:[._\-][a-z0-9]+)+", n):
                if re.sub(r"[^a-z0-9]","",raw) == re.sub(r"[^a-z0-9]","",tn):
                    out.append(f"token-execucao-separador:{t}@{path}")

def check(plano, matriz):
    b = []
    # integridade da matriz
    if not isinstance(matriz, dict) or matriz.get("lane") != "w12-73-audio12" \
       or matriz.get("kernel") != "7.3" or matriz.get("flashable") is not False \
       or matriz.get("hw") != 0 or isinstance(matriz.get("hw"), bool) \
       or matriz.get("authorizes") is not False:
        b.append("matriz-integridade")
    dims_m = matriz.get("dimensoes") if isinstance(matriz, dict) else None
    if not isinstance(dims_m, list) or len(dims_m) != 16:
        b.append("matriz-dimensoes"); dims_m = dims_m if isinstance(dims_m, list) else []
    ref = {}
    for d in dims_m:
        if not isinstance(d, dict) or set(d) != DIM_KEYS or d.get("id") in ref:
            b.append("matriz-dimensao-invalida"); continue
        ref[d["id"]] = d
        if d.get("acoes_permitidas") != []: b.append(f"matriz-acoes:{d.get('id')}")
    for q in ("dl0-dai-quarentena","dl1-dai-quarentena","fs19xx-codec-dai-quarentena"):
        d = ref.get(q, {})
        if d.get("estado") != "quarentena" or d.get("risco") != "critico":
            b.append(f"matriz-quarentena:{q}")
    if not isinstance(plano, dict):
        return BLOQUEADO, b + ["plano-nao-objeto"]
    if set(plano) != PLAN_KEYS: b.append("chaves-plano")
    if plano.get("lane") != "w12-73-audio12": b.append("lane")
    if plano.get("kernel") != "7.3": b.append("kernel")
    if plano.get("hardware") != "MT6899-rodin": b.append("hardware")
    if plano.get("flashable") is not False: b.append("flashable")
    if plano.get("hw") != 0 or isinstance(plano.get("hw"), bool): b.append("hw")
    for f in ["executar","authorizes"] + FLAGS:
        if plano.get(f) is not False: b.append(f"flag:{f}")
    if plano.get("acoes_agora") != []: b.append("acoes-agora")
    p = plano.get("proibidos")
    if not isinstance(p, list) or sorted(map(str,p)) != sorted(PROIBIDOS) \
       or len(p) != len(set(map(str,p))):
        b.append("proibidos-exatos")
    dims = plano.get("dimensoes")
    if not isinstance(dims, list): b.append("dimensoes-tipo"); dims = []
    seen = []
    for d in dims:
        if not isinstance(d, dict): b.append("dimensao-tipo"); continue
        if set(d) != DIM_KEYS: b.append(f"chaves-dimensao:{d.get('id')}")
        i = d.get("id"); seen.append(i)
        r = ref.get(i)
        if r is None: b.append(f"dimensao-desconhecida:{i}"); continue
        for k in ("estado","risco","gate"):
            if d.get(k) != r.get(k): b.append(f"{k}-diverge:{i}")
        vals = []
        for k in ("criterio","evidencia","lacuna"):
            v = d.get(k)
            if not isinstance(v, str) or not v.strip(): b.append(f"vazio-{k}:{i}")
            else: vals.append(v.strip())
        if len(vals) == 3 and len(set(vals)) != 3: b.append(f"textos-nao-distintos:{i}")
        if d.get("acoes_permitidas") != []: b.append(f"acoes-permitidas:{i}")
    if sorted(map(str,seen)) != sorted(ref) or len(seen) != len(set(map(str,seen))):
        b.append("dimensoes-conjunto")
    _scan(plano, "plano", b)
    b = sorted(set(b))
    return (TETO, []) if not b else (BLOQUEADO, b)

def main(argv):
    if len(argv) != 2:
        print("uso: audio12_checker.py <plano.json>"); return 2
    try:
        plano = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        matriz = json.loads((HERE/"matriz.json").read_text(encoding="utf-8"))
    except Exception as e:
        print(f"ERRO_LEITURA {e}"); return 2
    veredito, bloqueadores = check(plano, matriz)
    print(veredito)
    for x in bloqueadores: print(f"- {x}")
    return 0 if veredito == TETO else 1

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
