#!/usr/bin/env python3
"""Fail-closed: docs/roadmap.md x AGENTS.md consistentes e sem inflação.

Valida só texto-fonte real (roadmap + AGENTS): matemática do placar,
gates G0-G5, lacunas 1-11 em ordem, travas duras, espelho no AGENTS e
ausência de segredo/IP privado/caminho-home. Não credita célula: quem
credita é prova (compilação/QEMU/HW), nunca este checker.
Uso: check-rodin-roadmap.py [raiz]  (default: raiz do repo pelo script)
"""
import re
import sys
from pathlib import Path

TOTAL = 190
errors = []


def err(msg):
    errors.append(msg)


def pct(n):
    return f"{n / TOTAL * 100:.2f}".replace(".", ",")


def check(root):
    roadmap_p = root / "docs" / "roadmap.md"
    agents_p = root / "AGENTS.md"
    for p in (roadmap_p, agents_p):
        if not p.is_file():
            err(f"ausente: {p.relative_to(root)}")
    if errors:
        return
    rm = roadmap_p.read_text(encoding="utf-8")
    ag = agents_p.read_text(encoding="utf-8")

    # Placar: exatamente um estado canônico, matemática fechada.
    m = re.findall(r"(\d+,\d\d)% offline \((\d+)/190 células\), HW (\d+)/190",
                   rm)
    if len(m) != 1:
        err(f"estado do placar: {len(m)} ocorrências, esperado 1")
        done = hw = None
    else:
        shown, done, hw = m[0][0], int(m[0][1]), int(m[0][2])
        if shown != pct(done):
            err(f"placar {shown}% != {done}/190 = {pct(done)}%")
        if not 0 <= done <= TOTAL or not 0 <= hw <= TOTAL:
            err(f"placar fora de 0..190: done={done} hw={hw}")
        if hw > done:
            err(f"HW {hw} > offline {done}: HW é subconjunto provado")
        falta = re.search(r"Faltam (\d+) células", rm)
        if not falta or int(falta.group(1)) != TOTAL - done:
            err(f"'Faltam N células' != {TOTAL - done}")
        cel = re.search(r"\+(\d+,\d\d)%", rm)
        if not cel or cel.group(1) != pct(1):
            err(f"valor da célula != +{pct(1)}%")
        if done < TOTAL and re.search(r"^190/190 células com prova, HW provado"
                                      r" subsistema a subsistema, gates G0–G4"
                                      r" fechados\s*$", rm, re.M) is None:
            err("definição de 100% ausente/alterada antes de 190/190")

    # NAO-FLASHABLE e G5 enquanto não for 190/190 com HW total.
    if done is not None and (done < TOTAL or hw < TOTAL):
        if rm.count("NAO-FLASHABLE") < 2:
            err("NAO-FLASHABLE deve abrir e fechar o roadmap")
        if "G5 autorizado" in rm and "Até lá: NAO-FLASHABLE" not in rm:
            err("G5 citado sem a trava NAO-FLASHABLE")
        for claim in (r"flash autorizado", r"pronto para flash",
                      r"HW provado(?! subsistema)", r"100% (conclu|pronto)"):
            if re.search(claim, rm, re.I):
                err(f"alegação proibida com HW={hw}: /{claim}/")

    # Anti-inflação: crédito só com prova, md/checker não creditam.
    for needle in ("Placar só sobe com prova",
                   "nunca com markdown/checker de papel",
                   "disabled até provider+prova"):
        if needle not in rm:
            err(f"regra anti-inflação ausente: {needle!r}")

    # Gates G0..G5 exatamente uma vez na tabela; G5 BLOQUEADO.
    for g in range(6):
        rows = re.findall(rf"^\| G{g} ", rm, re.M)
        if len(rows) != 1:
            err(f"gate G{g}: {len(rows)} linhas, esperado 1")
    if not re.search(r"^\| G5 flash \|.*BLOQUEADO \|$", rm, re.M):
        err("G5 flash não está BLOQUEADO")
    if "OK explícito do Deivison" not in rm:
        err("G5 sem OK explícito do Deivison")

    # Lacunas numeradas 1..11 em ordem, sem buraco nem duplicado.
    sec = rm.split("## Lacunas", 1)[-1].split("\n## ", 1)[0]
    nums = [int(n) for n in re.findall(r"^(\d+)\. \*\*", sec, re.M)]
    if nums != list(range(1, 12)):
        err(f"lacunas fora de 1..11 em ordem: {nums}")

    # Travas duras completas.
    for needle in ("flash/reboot/fastboot", "UFS/GPT", "DL0/FS19xx",
                   "enroll sem OK explícito do Deivison"):
        if needle not in rm:
            err(f"trava ausente no roadmap: {needle!r}")

    # AGENTS espelha placar/HW/NAO-FLASHABLE e aponta o roadmap+checker.
    if done is not None:
        for needle in (f"placar {done}/190 ({pct(done)}% offline)",
                       f"HW={hw}", "NAO-FLASHABLE", "docs/roadmap.md",
                       "scripts/check-rodin-roadmap.py"):
            if needle not in ag:
                err(f"AGENTS sem espelho: {needle!r}")
    for needle in ("zero flash/reboot/UFS/GPT/DL0-FS19xx/enroll",
                   "sem OK explícito do Deivison",
                   "placar só sobe com prova"):
        if needle not in ag:
            err(f"AGENTS sem trava: {needle!r}")

    # Vazamento: segredo, IP privado, caminho-home em qualquer dos dois.
    for name, text in (("roadmap", rm), ("AGENTS", ag)):
        if re.search(r"\b(?:100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])|"
                     r"192\.168|10\.\d+|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\b",
                     text):
            err(f"{name}: IP privado")
        if re.search(r"/home/[a-z]|~/\.ssh|BEGIN [A-Z ]*PRIVATE KEY|"
                     r"(?i:api[_-]?key|token|password|senha)\s*[:=]\s*\S+",
                     text):
            err(f"{name}: segredo/caminho-home")
        if re.search(r"\b(TODO|FIXME|XXX)\b", text):
            err(f"{name}: placeholder TODO/FIXME/XXX")


def main(argv):
    root = (Path(argv[1]) if len(argv) > 1
            else Path(__file__).resolve().parent.parent)
    check(root)
    if errors:
        for e in errors:
            print(f"FAIL roadmap: {e}")
        return 1
    print("PASS roadmap: placar/gates/lacunas/travas/AGENTS consistentes "
          "(NAO-FLASHABLE, sem crédito por papel)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
