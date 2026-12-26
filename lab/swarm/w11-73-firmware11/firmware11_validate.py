"""firmware11: desenho request_firmware rodin MT6899 — blobs null, licenca nunca alegada.
NAO-FLASHABLE, HW=0, authorizes=false. Sem download, sem blob, sem alegacao de licenca."""
import re
LANE="w11-73-firmware11"; FLASHABLE=False; HW=0; AUTHORIZES=False
SUBS={"gpu","connsys","audio","cam","isp","modem","bt","wifi","touch","charger","pmic","dsp"}
NAME_RE=re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
FORBIDDEN_KEYS={"blob_b64","data","payload","url","download_url","sha256_of_blob","license","license_claim","spdx","redistributable","proprietary_ok"}
def validate(m):
    errs=[]
    if not isinstance(m,dict): return ["manifest nao-objeto"]
    if m.get("lane")!=LANE: errs.append("lane divergente")
    if m.get("flashable") is not False: errs.append("flashable deve ser false (NAO-FLASHABLE)")
    if m.get("hw")!=0: errs.append("hw deve ser 0")
    if m.get("authorizes") is not False: errs.append("authorizes deve ser false")
    if m.get("blobs") is not None: errs.append("blobs deve ser null (nunca baixar/incluir firmware)")
    if m.get("license_claim") is not None: errs.append("license_claim deve ser null (licenca nunca alegada)")
    reqs=m.get("requests")
    if not isinstance(reqs,list) or not reqs: errs.append("requests vazio"); reqs=reqs or []
    seen=set()
    for r in reqs:
        if not isinstance(r,dict): errs.append("request nao-objeto"); continue
        for k in r:
            if k in FORBIDDEN_KEYS: errs.append(f"chave proibida: {k}")
        name=r.get("name","")
        if not isinstance(name,str) or not NAME_RE.match(name): errs.append(f"nome invalido: {name!r}")
        if ".." in name or "/" in name or "\\" in name: errs.append(f"traversal no nome: {name!r}")
        if name in seen: errs.append(f"request duplicado: {name}")
        seen.add(name)
        if r.get("subsystem") not in SUBS: errs.append(f"subsystem invalido: {r.get('subsystem')!r}")
        if r.get("blob") is not None: errs.append("blob do request deve ser null")
        if r.get("present_on_device") is not None: errs.append("present_on_device deve ser null (nao medido, HW=0)")
        if r.get("fallback") not in ("fail-closed","defer","disabled"): errs.append("fallback deve ser fail-closed/defer/disabled")
        if r.get("async") not in (True,False): errs.append("async deve ser bool (desenho request_firmware_nowait vs sincrono)")
    return errs
