#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed TOTAL status coverage for the rodin (MT6899) DTB.

NAO-FLASHABLE guard for the Linux 7.3 bring-up DT.  Unlike the old
hardcoded path list in build-rodin-dtb.sh (partial: a node flipped
to "okay" outside that list passed unnoticed), this enumerates
EVERY node in the compiled DTB twice, independently:

  * dtc -I dtb -O dts decompiles the whole tree (paths + status);
  * fdtget -l walks the whole tree and fdtget reads back the
    status of every node; both views must agree node-for-node.

Rules, all must hold or exit 1:
  1. dtc AND fdtget must both be present (env DTC/FDTGET or PATH).
     Missing either is a FAIL, never a skip: without both tools
     the status map cannot be proven.
  2. Input is a real DTB (magic d00dfeed, non-empty).  Text DTS,
     truncated or empty input fails closed.
  3. Exactly one node has status = "okay": /soc/serial@11001000
     (uart0).  Every other node carrying a status must be exactly
     "disabled" -- "ok", "fail", "fail-*" or anything else fails.
     uart1-uart3 must exist and be explicitly disabled.
  4. Total coverage of implicit nodes: a node WITHOUT status is
     implicitly enabled in DT semantics, so it is allowed only if
       (a) it is structural (STRUCTURAL_* below: root, cpus,
           thermal-zones, fixed clocks, GIC, PSCI, timer, memory,
           reserved-memory/pmsg, simple-bus containers), or
       (b) an ancestor is status = "disabled" (inert subtree:
           pin groups, regulators, power-domains, ports, ...).
     Any other no-status node is an implicitly enabled peripheral
     and fails.  Adding a structural exception is a deliberate,
     reviewed edit to this file -- never a silent pass.
  5. Anti-partial floors: >= 300 total nodes and >= 100 disabled
     nodes (measured 370 / 154 on the consolidated tree), so a
     truncated or stub DTB cannot pass by having nothing to check.

Usage: check-rodin-status-coverage.py <mt6899-rodin.dtb>
Exit: 0 PASS, 1 FAIL (rule violated / unprovable), 2 usage error.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

UART0 = "/soc/serial@11001000"
UART_SIBLINGS = ["/soc/serial@11002000", "/soc/serial@11003000",
                 "/soc/serial@11004000"]
MIN_TOTAL_NODES = 300
MIN_DISABLED_NODES = 100
DTB_MAGIC = bytes.fromhex("d00dfeed")

# Rule 4(a): implicitly-enabled nodes that are not peripherals.
# Measured against the consolidated mt6899-rodin tree (370 nodes:
# 1 okay, 154 disabled, 215 no-status, 0 unexplained).
STRUCTURAL_EXACT = {
    "/", "/aliases", "/chosen", "/__symbols__",
    "/clk13m", "/clk26m", "/ulposc",         # fixed-clock (ulposc: lane 10 vendor)
    "/interrupt-controller@c400000",          # arm,gic-v3
    "/memory@40000000", "/odm", "/soc",       # memory, simple-bus
    "/psci", "/timer",                        # arm,psci-1.0, armv8-timer
    "/reserved-memory", "/reserved-memory/pmsg@6ec00000",
}
STRUCTURAL_PREFIXES = ("/cpus", "/thermal-zones")

STATUS_RE = re.compile(r'^status\s*=\s*"([^"]*)"$')


class Fail(Exception):
    pass


def tool(env_name, default):
    cand = os.environ.get(env_name) or default
    path = shutil.which(cand) if "/" not in cand else (
        cand if os.access(cand, os.X_OK) else None)
    if not path:
        raise Fail(f"{default} not found (env {env_name}={cand!r}); "
                   "status coverage cannot be proven, fail closed")
    return path


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Fail(f"cannot run {cmd[0]}: {exc}")


def parse_dtc_dts(text):
    """Parse dtc-decompiled DTS into {path: status-or-None}.

    Decompiled output is fully merged (no &label overrides, no
    includes); labels may still prefix node names.  String-aware
    brace walk; anything unmodelled fails closed.
    """
    nodes, stack, buf = {}, [], []
    i, n, in_str = 0, len(text), False

    def curpath():
        parts = [name for name in stack if name != "/"]
        return "/" + "/".join(parts) if parts else "/"

    while i < n:
        ch = text[i]
        if in_str:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                buf.append(text[i + 1])
                i += 1
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
            buf.append(ch)
        elif ch == "{":
            header = " ".join("".join(buf).split())
            buf = []
            if header.startswith("&") or "/incbin/" in header:
                raise Fail(f"unmodelled node header in dtc output: {header!r}")
            name = header.split(":")[-1].strip()
            if not name or " " in name:
                raise Fail(f"unparsable node header in dtc output: {header!r}")
            stack.append(name)
            path = curpath()
            if path in nodes:
                raise Fail(f"duplicate node path in dtc output: {path}")
            nodes[path] = None
        elif ch == ";":
            stmt = " ".join("".join(buf).split())
            buf = []
            if not stack:
                # '' is the ';' closing the root node.
                if stmt and stmt not in ("/dts-v1/", "/plugin/") and \
                        not stmt.startswith("/memreserve/"):
                    raise Fail(f"statement outside any node: {stmt!r}")
                i += 1
                continue
            m = STATUS_RE.match(stmt)
            if m:
                path = curpath()
                if nodes[path] is not None:
                    raise Fail(f"{path}: duplicate status in dtc output")
                nodes[path] = m.group(1)
            elif stmt.startswith("status"):
                raise Fail(f"{curpath()}: unparsable status: {stmt!r}")
        elif ch == "}":
            if "".join(buf).strip():
                raise Fail(f"junk before '}}': {''.join(buf).strip()!r}")
            buf = []
            if not stack:
                raise Fail("unbalanced '}' in dtc output")
            stack.pop()
        else:
            buf.append(ch)
        i += 1
    if in_str:
        raise Fail("unterminated string in dtc output")
    if stack:
        raise Fail(f"unbalanced '{{' in dtc output: {len(stack)} open")
    if not nodes:
        raise Fail("dtc decompiled to zero nodes")
    return nodes


def fdtget_walk(fdtget, dtb):
    """Every node path via fdtget -l, breadth-first from /."""
    seen, queue = set(), ["/"]
    while queue:
        path = queue.pop()
        if path in seen:
            raise Fail(f"fdtget walk revisited {path} (cycle?)")
        seen.add(path)
        r = run([fdtget, "-l", str(dtb), path])
        if r.returncode != 0:
            raise Fail(f"fdtget -l {path} failed rc={r.returncode}: "
                       f"{r.stderr.strip()}")
        for child in r.stdout.split():
            queue.append(("/" + child) if path == "/"
                         else (path + "/" + child))
    return seen


def fdtget_status(fdtget, dtb, path):
    r = run([fdtget, str(dtb), path, "status"])
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def ancestors(path):
    parts = path.strip("/").split("/") if path != "/" else []
    return ["/"] + ["/" + "/".join(parts[:i])
                    for i in range(1, len(parts))]


def check(nodes):
    errors = []
    total = len(nodes)
    okay = sorted(p for p, s in nodes.items() if s == "okay")
    disabled = sorted(p for p, s in nodes.items() if s == "disabled")
    other = sorted((p, s) for p, s in nodes.items()
                   if s is not None and s not in ("okay", "disabled"))
    nostatus = sorted(p for p, s in nodes.items() if s is None)

    if total < MIN_TOTAL_NODES:
        errors.append(f"only {total} nodes (< {MIN_TOTAL_NODES}): "
                      "partial/stub DTB, fail closed")
    if len(disabled) < MIN_DISABLED_NODES:
        errors.append(f"only {len(disabled)} disabled nodes "
                      f"(< {MIN_DISABLED_NODES}): partial DTB?")
    if okay != [UART0]:
        errors.append(f"exactly 1 status=\"okay\" required at {UART0}, "
                      f"found {len(okay)}: {okay}")
    for path, value in other:
        errors.append(f"{path}: status={value!r}, want \"disabled\" "
                      "(only uart0 may be enabled)")
    for path in UART_SIBLINGS:
        if nodes.get(path) != "disabled":
            errors.append(f"{path}: status={nodes.get(path)!r}, "
                          "want explicit \"disabled\"")

    structural = inert = 0
    for path in nostatus:
        if path in STRUCTURAL_EXACT or any(
                path == p or path.startswith(p + "/")
                for p in STRUCTURAL_PREFIXES):
            structural += 1
        elif any(nodes.get(a) == "disabled" for a in ancestors(path)):
            inert += 1
        else:
            errors.append(f"{path}: no status and no disabled ancestor "
                          "-- implicitly enabled, fail closed")
    counts = (total, len(okay), len(disabled), structural, inert)
    return errors, counts


def main(argv):
    if len(argv) != 2:
        print("usage: check-rodin-status-coverage.py <dtb>",
              file=sys.stderr)
        return 2
    dtb = Path(argv[1])
    try:
        dtc = tool("DTC", "dtc")
        fdtget = tool("FDTGET", "fdtget")
        if not dtb.is_file():
            raise Fail(f"no such dtb: {dtb}")
        with dtb.open("rb") as fh:
            magic = fh.read(4)
        if magic != DTB_MAGIC:
            raise Fail(f"{dtb}: not a DTB (magic {magic.hex() or 'empty'}, "
                       "want d00dfeed), fail closed")

        r = run([dtc, "-I", "dtb", "-O", "dts", "-o", "-", str(dtb)])
        if r.returncode != 0 or not r.stdout.strip():
            raise Fail(f"dtc decompile failed rc={r.returncode}: "
                       f"{r.stderr.strip()}")
        nodes = parse_dtc_dts(r.stdout)

        walked = fdtget_walk(fdtget, dtb)
        if walked != set(nodes):
            raise Fail("dtc/fdtget node sets disagree: "
                       f"only-dtc={sorted(set(nodes) - walked)} "
                       f"only-fdtget={sorted(walked - set(nodes))}")
        for path in sorted(nodes):
            live = fdtget_status(fdtget, dtb, path)
            if live != nodes[path]:
                raise Fail(f"{path}: dtc status={nodes[path]!r} but "
                           f"fdtget status={live!r}, fail closed")

        errors, (total, nokay, ndis, nstruct, ninert) = check(nodes)
    except Fail as exc:
        print(f"FAIL: {exc}")
        return 1
    print(f"  nodes={total} okay={nokay} ({UART0}) disabled={ndis} "
          f"no-status structural={nstruct} under-disabled={ninert}")
    if errors:
        for err in errors:
            print(f"FAIL: {err}")
        return 1
    print("PASS: total status coverage, sole okay = uart0, "
          "all other status nodes disabled, no implicit peripherals")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
