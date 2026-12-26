#!/usr/bin/env python3
"""w11-73-socinfo11: desenho offline do sysfs SoC info (soc0) MT6899/rodin.

NAO-FLASHABLE, HW=0, authorizes=false. Sem probe/MMIO/efuse/nvmem real,
sem serial/IMEI reais (so placeholders sinteticos em fixtures negativas).

Eixo NOVO (nenhum docs/swarm/*soc* anterior): quais atributos soc0 podem
existir, com que fonte, formato e permissao -- e quais NUNCA podem.
Regra central de privacidade: identificador unico por aparelho
(serial_number, IMEI, MAC, UID de efuse, hash estavel de qualquer um)
nao entra no sysfs em nenhuma permissao, nem 0400 root: sysfs vaza via
log/bugreport/backup e vira fingerprint permanente. Revisao (stepping)
e soc_id ficam null: sem fonte primaria provada, atributo ausente --
nunca "", "unknown", 0 ou valor chutado.
"""
import re

LANE = "w11-73-socinfo11"
# Atributos candidatos do ABI soc0 (desenho; presenca exige fonte+gate).
ATTRS = ("family", "machine", "revision", "soc_id", "type")
# Proibidos sempre, mesmo root-only / hasheados / truncados.
FORBIDDEN_ATTRS = ("serial_number", "serial", "imei", "mac", "mac_address",
                   "uid", "chip_uid", "efuse_uid", "unique_id", "android_id")
# Fontes proibidas para qualquer atributo (identificador unico / bootloader).
FORBIDDEN_SOURCES = ("cmdline_serialno", "imei", "efuse_uid", "nvmem_uid",
                     "mac_address", "serial_number", "hash_of_serial",
                     "hash_of_imei", "bootloader_serial")
ALLOWED_SOURCES = ("dt_compatible", "vendor_header", "trm", "upstream_abi",
                   "board_dt_model")
PLACEHOLDERS = ("", "unknown", "Unknown", "UNKNOWN", "n/a", "N/A", "none",
                "None", "null", "0", "-", "tbd", "TBD", "default")
GATES = ("fonte_family_machine_provada", "fonte_revision_stepping_provada",
         "fonte_soc_id_mapping_provada", "abi_soc0_upstream_conferida",
         "revisao_privacidade_aprovada", "dt_node_compatible_provado",
         "ok_explicito_hardware")
MAX_VALUE_LEN = 64
_VALUE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._+\-/]*$")
_DIGITS15_RE = re.compile(r"(?<!\d)\d{15}(?!\d)")          # IMEI-like
_MAC_RE = re.compile(r"([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}")
_IPV4_RE = re.compile(r"\b\d{1,3}(\.\d{1,3}){3}\b")
_HOME_RE = re.compile(r"/home/[A-Za-z0-9_.-]+/")


def hygiene(obj, errs, path="$"):
    """Scan de higiene: so sobre objetos/arquivos desta lane."""
    if isinstance(obj, str):
        for name, rx in (("imei-like-15d", _DIGITS15_RE), ("mac", _MAC_RE),
                         ("ipv4", _IPV4_RE), ("home-path", _HOME_RE)):
            if rx.search(obj):
                errs.append(f"hygiene {path}: {name}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            hygiene(k, errs, f"{path}.<key>")
            hygiene(v, errs, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hygiene(v, errs, f"{path}[{i}]")
    return errs


def _is_bool(v):
    return type(v) is bool


def validate_attribute(attr):
    """Um atributo soc0 do desenho. Retorna lista de erros (fail-closed)."""
    e = []
    if not isinstance(attr, dict):
        return [f"atributo nao-dict: {attr!r}"]
    if set(attr) != {"name", "value", "source", "mode", "present"}:
        e.append(f"atributo chaves exatas name/value/source/mode/present: {sorted(attr)}")
        return e
    name, value, source, mode, present = (attr["name"], attr["value"],
                                          attr["source"], attr["mode"],
                                          attr["present"])
    if not isinstance(name, str) or not name:
        e.append(f"name invalido: {name!r}")
        return e
    if name in FORBIDDEN_ATTRS:
        e.append(f"atributo proibido (identificador unico): {name}")
        return e
    if name not in ATTRS:
        e.append(f"atributo fora do ABI soc0 desenhado: {name}")
        return e
    if _is_bool(present) is False:
        e.append(f"{name}.present deve ser bool: {present!r}")
    # Somente leitura, sempre: sem store handler, sem escrita.
    if _is_bool(mode) or type(mode) is not int or mode != 0o444:
        e.append(f"{name}.mode deve ser 0o444 int (read-only): {mode!r}")
    if source in FORBIDDEN_SOURCES:
        e.append(f"{name}.source proibida (identificador unico): {source}")
    elif source is not None and source not in ALLOWED_SOURCES:
        e.append(f"{name}.source desconhecida: {source!r}")
    if present is True:
        # Presente exige valor real + fonte provada. Sem fonte = ausente.
        if value is None:
            e.append(f"{name} present=true com value null")
        elif not isinstance(value, str):
            e.append(f"{name}.value deve ser str: {value!r}")
        elif value in PLACEHOLDERS or not value.strip():
            e.append(f"{name}.value placeholder proibido: {value!r} (omitir atributo)")
        elif len(value) > MAX_VALUE_LEN:
            e.append(f"{name}.value longo demais: {len(value)}>{MAX_VALUE_LEN}")
        elif "\n" in value or "\x00" in value or value != value.strip():
            e.append(f"{name}.value com newline/NUL/espaco de borda")
        elif not _VALUE_RE.match(value):
            e.append(f"{name}.value fora do charset ASCII imprimivel seguro")
        if source is None:
            e.append(f"{name} present=true sem fonte provada (value inventado?)")
    elif present is False:
        # Ausente = null + sem fonte alegada. Nada de arquivo vazio/placeholder.
        if value is not None:
            e.append(f"{name} present=false mas value={value!r} (deve ser null)")
        if source is not None:
            e.append(f"{name} present=false mas source={source!r} (deve ser null)")
    return e


def validate_design(d):
    """Desenho completo (inventory ou fixture). Fail-closed estrito."""
    e = []
    if not isinstance(d, dict):
        return ["desenho nao-dict"]
    hygiene(d, e)
    if d.get("lane") != LANE:
        e.append(f"lane divergente: {d.get('lane')!r}")
    if d.get("linux") != "7.3" or d.get("soc") != "MT6899":
        e.append("linux/soc devem ser 7.3/MT6899")
    # Travas: tipos exatos, "false" string e bool-como-int reprovam.
    if d.get("flashable") is not False:
        e.append(f"flashable deve ser false bool: {d.get('flashable')!r}")
    if d.get("authorizes") is not False:
        e.append(f"authorizes deve ser false bool: {d.get('authorizes')!r}")
    if d.get("probe") is not False:
        e.append(f"probe deve ser false bool: {d.get('probe')!r}")
    hw = d.get("hw")
    if _is_bool(hw) or type(hw) is not int or hw != 0:
        e.append(f"hw deve ser int 0: {hw!r}")
    if d.get("status") != "disabled":
        e.append(f"status deve ser disabled: {d.get('status')!r}")
    if d.get("sysfs_path") != "/sys/devices/soc0":
        e.append(f"sysfs_path desenhado deve ser /sys/devices/soc0: {d.get('sysfs_path')!r}")
    if d.get("debugfs_mirror") is not False:
        e.append("debugfs_mirror deve ser false (sem copia que vaze identificador)")
    # Revisao e soc_id: null nesta lane, sem excecao (gate de fonte aberto).
    for k in ("revision", "soc_id"):
        if d.get(k) is not None:
            e.append(f"{k} deve ser null sem fonte primaria: {d.get(k)!r}")
    attrs = d.get("attributes")
    if not isinstance(attrs, list) or not attrs:
        e.append("attributes deve ser lista nao-vazia")
        attrs = []
    names = [a.get("name") for a in attrs if isinstance(a, dict)]
    if len(names) != len(set(names)):
        e.append(f"atributos duplicados: {names}")
    for a in attrs:
        e.extend(validate_attribute(a))
    # revision/soc_id presentes contradizem o null de topo.
    for a in attrs:
        if isinstance(a, dict) and a.get("name") in ("revision", "soc_id") \
                and a.get("present") is True:
            e.append(f"{a['name']} present=true com gate de fonte aberto (null)")
    gates = d.get("enable_gates")
    if not isinstance(gates, list) or [g.get("id") for g in gates
                                       if isinstance(g, dict)] != list(GATES):
        e.append("enable_gates devem ser os 7 gates exatos, em ordem")
    else:
        for g in gates:
            if set(g) != {"id", "satisfied"} or g.get("satisfied") is not False:
                e.append(f"gate deve estar satisfied=false bool: {g!r}")
    return e


def classify(fixture):
    """'pass' se o desenho da fixture valida, senao 'refused'."""
    return "pass" if not validate_design(fixture) else "refused"
