"""Parsers de intake futuro (sintetico); nao provam HW nem frequencia rodin."""
import re
def parse_frequencias(texto):
    if not isinstance(texto,str) or not texto.strip(): raise ValueError("vazio")
    toks=texto.split()
    if any(not re.fullmatch(r"[0-9]+",t) for t in toks): raise ValueError("token nao inteiro")
    vals=[int(t) for t in toks]
    if any(v<=0 for v in vals): raise ValueError("nao positivo")
    if len(set(vals))!=len(vals): raise ValueError("duplicada")
    if vals!=sorted(vals): raise ValueError("nao monotonica")
    return vals
def parse_governors(texto,conhecidos):
    if not isinstance(texto,str) or not texto.strip(): raise ValueError("vazio")
    toks=texto.split()
    if len(set(toks))!=len(toks): raise ValueError("duplicado")
    if any(t not in conhecidos for t in toks): raise ValueError("governor desconhecido")
    return toks
def parse_threshold(texto):
    # Intake generico 0..100; spec rodin mantem null ate fonte primaria.
    if not isinstance(texto,str) or not re.fullmatch(r"[0-9]+",texto.strip()): raise ValueError("nao inteiro")
    v=int(texto.strip())
    if not 0<=v<=100: raise ValueError("fora de 0..100")
    return v
