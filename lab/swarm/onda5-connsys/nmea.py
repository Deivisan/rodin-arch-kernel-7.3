"""Parser NMEA 0183 puro (offline): sem I/O, sem device, sem rede.
Checksum XOR obrigatorio; fail-closed em tudo."""
import re

MAX_LEN = 82
_ALLOWED = {"GGA", "RMC", "GSA", "GSV", "VTG", "GLL"}
_RE = re.compile(r"^\$([A-Z]{2})([A-Z]{3}),([^*]*)\*([0-9A-Fa-f]{2})$")

class NMEAError(ValueError):
    pass

def checksum(body):
    c = 0
    for ch in body:
        c ^= ord(ch)
    return c

def _coord(v, hemi, deg_digits):
    if v == "" and hemi == "":
        return None
    if not v or hemi not in "NSEW":
        raise NMEAError("coord/hemi")
    try:
        raw = float(v)
    except ValueError:
        raise NMEAError("coord nan")
    deg = int(raw // 100)
    minutes = raw - deg * 100
    if minutes >= 60 or deg > (90 if deg_digits == 2 else 180):
        raise NMEAError("coord range")
    dec = deg + minutes / 60.0
    return -dec if hemi in "SW" else dec

def _f(v):
    if v == "":
        return None
    try:
        return float(v)
    except ValueError:
        raise NMEAError("float")

def _i(v):
    if v == "":
        return None
    try:
        return int(v)
    except ValueError:
        raise NMEAError("int")

def parse(sentence):
    if not isinstance(sentence, str):
        raise NMEAError("tipo")
    s = sentence.strip()
    if len(s) > MAX_LEN or len(s) < 10:
        raise NMEAError("tamanho")
    if any(ord(c) < 32 or ord(c) > 126 for c in s):
        raise NMEAError("nao-ascii")
    m = _RE.match(s)
    if not m:
        raise NMEAError("formato/checksum ausente")
    talker, kind, rest, ck = m.groups()
    if kind not in _ALLOWED:
        raise NMEAError("sentenca nao permitida " + kind)
    if checksum(talker + kind + "," + rest) != int(ck, 16):
        raise NMEAError("checksum")
    f = rest.split(",")
    out = {"talker": talker, "type": kind, "fields": f, "fix": False}
    if kind == "GGA":
        if len(f) != 14:
            raise NMEAError("GGA campos")
        out.update(time=f[0], lat=_coord(f[1], f[2], 2),
                   lon=_coord(f[3], f[4], 3), quality=_i(f[5]),
                   sats=_i(f[6]), hdop=_f(f[7]), alt_m=_f(f[8]))
        out["fix"] = (out["quality"] or 0) > 0 and out["lat"] is not None
    elif kind == "RMC":
        if len(f) not in (11, 12, 13) or f[1] not in "AV":
            raise NMEAError("RMC campos/status")
        out.update(time=f[0], status=f[1], lat=_coord(f[2], f[3], 2),
                   lon=_coord(f[4], f[5], 3), speed_kn=_f(f[6]),
                   course=_f(f[7]), date=f[8])
        out["fix"] = f[1] == "A" and out["lat"] is not None
    elif kind == "GLL":
        if len(f) not in (6, 7) or f[5] not in "AV":
            raise NMEAError("GLL campos/status")
        out.update(lat=_coord(f[0], f[1], 2), lon=_coord(f[2], f[3], 3),
                   time=f[4], status=f[5])
        out["fix"] = f[5] == "A" and out["lat"] is not None
    elif kind == "GSA":
        if len(f) not in (17, 18) or f[1] not in "123":
            raise NMEAError("GSA campos/fix")
        out.update(mode=f[0], fix_type=int(f[1]), pdop=_f(f[14]),
                   hdop=_f(f[15]), vdop=_f(f[16]))
        out["fix"] = out["fix_type"] > 1
    elif kind == "GSV":
        if len(f) < 3 or (len(f) - 3) % 4:
            raise NMEAError("GSV campos")
        out.update(msgs=_i(f[0]), msg=_i(f[1]), sats_in_view=_i(f[2]),
                   sats=[{"prn": _i(f[i]), "elev": _i(f[i + 1]),
                          "azim": _i(f[i + 2]), "snr": _i(f[i + 3])}
                         for i in range(3, len(f), 4)])
    elif kind == "VTG":
        if len(f) not in (8, 9):
            raise NMEAError("VTG campos")
        out.update(course_true=_f(f[0]), course_mag=_f(f[2]),
                   speed_kn=_f(f[4]), speed_kmh=_f(f[6]))
    return out

def parse_stream(text):
    """Offline linha a linha; linha invalida aborta (fail-closed)."""
    if not isinstance(text, str):
        raise NMEAError("tipo")
    return [parse(l) for l in text.splitlines() if l.strip()]
