#!/usr/bin/env python3
# Mutantes da guarda de rotulo de placar (NAO-FLASHABLE, HW=0). Rodar:
#   python3 tests/test_placar_rotulo.py
# Fixtures peladas montadas por concatenacao p/ a guarda nao reprovar
# este proprio arquivo ao varrer tests/.
import os
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARDA = os.path.join(RAIZ, "scripts", "ci", "check-placar-rotulo.py")
PELADO = "153" + "/190"
PCT = "80" + ",53%"


def roda(arquivos, extras=()):
    """arquivos: {nome: texto|bytes|None}; None = nao criar (ausente)."""
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for nome, conteudo in arquivos.items():
            caminho = os.path.join(d, nome)
            if conteudo is not None:
                modo = "wb" if isinstance(conteudo, bytes) else "w"
                with open(caminho, modo) as fh:
                    fh.write(conteudo)
            paths.append(caminho)
        r = subprocess.run([sys.executable, GUARDA, *extras, *paths],
                           capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout + r.stderr


CASOS = [
    # (nome, arquivos, exit esperado)
    ("pelado FAIL", {"a.md": f"placar {PELADO}\n"}, 1),
    ("refutado PASS", {"a.md": f"placar {PELADO} refutado\n"}, 0),
    ("ausente FAIL", {"sumiu.md": None}, 1),
    ("pin PASS", {"a.md": "pin 54/190\n"}, 0),
    ("estrito PASS", {"a.md": "estrito 37/190\n"}, 0),
    ("stale+sha PASS", {"a.md": "137/190 stale @524f775\n"}, 0),
    ("nao-oficial PASS", {"a.md": f"{PELADO} nao-oficial\n"}, 0),
    ("hw PASS", {"a.md": "hardware 0/190 HW=0\n"}, 0),
    ("169 nao ratificado PASS",
     {"a.md": "169" + "/190 nao ratificado\n"}, 0),
    ("pct nao foi ratificado PASS",
     {"a.md": "88" + ",95% nao foi ratificado\n"}, 0),
    ("169 teto pelado FAIL", {"a.md": "teto " + "169" + "/190\n"}, 1),
    ("pct pelado FAIL", {"a.md": f"real {PCT}\n"}, 1),
    ("pct refutado PASS", {"a.md": f"{PCT} refutado\n"}, 0),
    ("um rotulo dois numeros FAIL",
     {"a.md": f"pin 54/190 e {PELADO}\n"}, 1),
    ("rotulo linha anterior PASS",
     {"a.md": f"refutado:\n{PELADO}\n"}, 0),
    ("sem placar PASS", {"a.md": "bateria 50% e nada\n"}, 0),
    ("binario FAIL", {"a.md": b"\xff\xfe\x00binario\n"}, 1),
    ("vazio PASS", {"a.md": ""}, 0),
]


def main():
    falhas = 0
    for nome, arquivos, esperado in CASOS:
        rc, saida = roda(arquivos)
        ok = rc == esperado
        falhas += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {nome}: exit={rc} "
              f"(esperado {esperado}) {saida.strip().splitlines()[:1]}")
    # Sem args = zero arquivos = FAIL (nunca PASS vazio).
    r = subprocess.run([sys.executable, GUARDA],
                       capture_output=True, text=True, timeout=30)
    ok = r.returncode == 1
    falhas += not ok
    print(f"{'ok  ' if ok else 'FAIL'} sem args FAIL: exit={r.returncode}")
    # Allowlist: entrada usada PASS, obsoleta FAIL.
    with tempfile.TemporaryDirectory() as d:
        alvo = os.path.join(d, "a.md")
        allow = os.path.join(d, "allow.tsv")
        with open(alvo, "w") as fh:
            fh.write(f"placar {PELADO}\n")
        with open(allow, "w") as fh:
            fh.write(f"{alvo}\tplacar {PELADO}\n")
        r = subprocess.run([sys.executable, GUARDA, "--allow", allow, alvo],
                           capture_output=True, text=True, timeout=30)
        ok = r.returncode == 0
        falhas += not ok
        print(f"{'ok  ' if ok else 'FAIL'} allow usada PASS: exit={r.returncode}")
        with open(alvo, "w") as fh:
            fh.write("sem numero\n")
        r = subprocess.run([sys.executable, GUARDA, "--allow", allow, alvo],
                           capture_output=True, text=True, timeout=30)
        ok = r.returncode == 1
        falhas += not ok
        print(f"{'ok  ' if ok else 'FAIL'} allow obsoleta FAIL: exit={r.returncode}")
    total = len(CASOS) + 3
    print(f"{'PASS' if not falhas else 'FAIL'} {total - falhas}/{total}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
