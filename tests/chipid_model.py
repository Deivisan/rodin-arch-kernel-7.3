#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Modelo executavel (offline) da discriminacao chip-id FT3683G dual-source.

NAO-FLASHABLE. Isto NAO e codigo de kernel e NAO contem registrador,
valor de chip-id, modo SPI ou timing real: a fonte vendor
(focaltech_touch_rodin / focal3683g na maquina de build local) nao foi portada
para a arvore 7.3, entao qualquer numero aqui seria inventado e
poderia cutucar o Goodix GT9916R populado nas outras unidades.

O modelo trava a *logica de decisao* fail-closed que o probe futuro
deve seguir. O descritor do chip-id so existe quando vier da fonte
vendor com proveniencia completa (arquivo, linha, sha256 do arquivo
vendor). Sem descritor provado: zero transacao SPI, retorno -ENODEV
-- exatamente o comportamento do esqueleto atual na base.

Invariantes modelados (ver DESIGN.md):
  1. O driver FocalTech nunca reivindica "xiaomi,touch-spi".
  2. No disabled (estado atual) => -ENODEV, zero transacao.
  3. Descritor ausente/incompleto/sem proveniencia => -ENODEV,
     zero transacao. Nunca "tentar ler e ver o que volta".
  4. IRQ (GPIO9, storm ~135/s no 6.6) nunca armada durante o ID.
  5. Uma unica leitura de ID (sem retry inventado); erro de bus,
     leitura curta/longa, tudo-zero, tudo-FF ou mismatch de mascara
     => power-down + -ENODEV, sem segunda tentativa.
  6. Match mascarado exato e o unico caminho de sucesso; em todo
     caminho de falha o power-down roda (try/finally).
  7. Tipos estritos: bool nao e int, string nao e bytes, etc.
"""
import dataclasses
import enum
import re

ENODEV = -19
EINVAL = -22

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SHARED_COMPATIBLE = "xiaomi,touch-spi"
FOCAL_COMPATIBLE = "focaltech,ft3683g"


class Verdict(enum.Enum):
    FOCAL_MATCH = "focal-match"
    NOT_FOCAL = "not-focal"          # ID lido, nao e FT3683G
    UNKNOWN = "unknown"              # nao deu para provar nada


@dataclasses.dataclass(frozen=True)
class VendorChipIdDescriptor:
    """Descritor do chip-id. TODOS os campos vem da fonte vendor.

    Nao existe instancia valida hoje: reg/expected/mask/read_len e a
    sequencia de power/reset so podem ser preenchidos copiando a
    fonte vendor na maquina de build local, com proveniencia. Os testes usam um
    descritor sintetico rotulado, que nao descreve hardware nenhum.
    """
    reg: int
    expected: int
    mask: int
    read_len: int
    byte_order: str             # "big"/"little", da fonte vendor
    power_steps: tuple          # sequencia vendor (strings abstratas)
    source_path: str            # arquivo vendor na maquina de build local
    source_line: int            # linha do registrador/valor
    source_sha256: str          # sha256 do arquivo vendor lido
    safe_on_goodix: bool        # vendor prova que a leitura nao
                                # perturba o GT9916R populado


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validate_descriptor(desc):
    """Retorna lista de erros; vazia = descritor utilizavel."""
    errs = []
    if desc is None:
        return ["descritor ausente: chip-id vendor nao portado"]
    if not isinstance(desc, VendorChipIdDescriptor):
        return [f"descritor de tipo errado: {type(desc).__name__}"]
    for name in ("reg", "expected", "mask", "read_len", "source_line"):
        if not _is_int(getattr(desc, name)):
            errs.append(f"{name} nao e int estrito: {getattr(desc, name)!r}")
    if errs:
        return errs
    if desc.reg < 0:
        errs.append("reg negativo")
    if not 1 <= desc.read_len <= 8:
        errs.append("read_len fora de 1..8")
    bits = desc.read_len * 8
    if desc.mask <= 0 or desc.mask >> bits:
        errs.append("mask zero ou maior que a leitura")
    if desc.expected < 0 or desc.expected >> bits:
        errs.append("expected fora da largura da leitura")
    if desc.expected == 0:
        errs.append("expected zero: assinatura de storm, nunca match")
    if desc.byte_order not in ("big", "little"):
        errs.append("byte_order invalido: endianness vendor desconhecida")
    if desc.expected & ~desc.mask:
        errs.append("expected tem bits fora da mask (comparacao impossivel)")
    if (not isinstance(desc.power_steps, tuple) or not desc.power_steps
            or not all(isinstance(s, str) and s.strip()
                       for s in desc.power_steps)):
        errs.append("power_steps vazio/invalido: sequencia vendor desconhecida")
    if not isinstance(desc.source_path, str) or not desc.source_path.strip():
        errs.append("source_path vazio: sem proveniencia vendor")
    if desc.source_line <= 0:
        errs.append("source_line invalida")
    if (not isinstance(desc.source_sha256, str)
            or not SHA256_RE.match(desc.source_sha256)):
        errs.append("source_sha256 invalido: sem proveniencia vendor")
    if desc.safe_on_goodix is not True:
        errs.append("leitura nao provada segura no GT9916R (vendor)")
    return errs


@dataclasses.dataclass
class ProbeContext:
    node_status: str            # "disabled" hoje; "okay" so pos-gates
    claimed_compatible: str     # compatible que o driver reivindica
    enable_authorized: bool     # OK explicito + providers + build proof
    irq_armed: bool             # GPIO9; deve ser False durante o ID
    board_contract_ok: bool     # teto 15 MHz, coords, FOD (base atual)


def discriminate(ctx, desc, read_id, power_up, power_down):
    """Decide FT3683G sim/nao. Retorna (Verdict, errno, n_transacoes).

    read_id(desc) -> bytes (uma leitura); power_up(steps)/power_down()
    sao callbacks abstratos. Em qualquer duvida: -ENODEV e, se o power
    chegou a subir, power_down roda antes de retornar.
    """
    # Gate 0: tipos do contexto (bool nao vira int, etc.).
    if not isinstance(ctx, ProbeContext):
        return Verdict.UNKNOWN, EINVAL, 0
    for flag in ("enable_authorized", "irq_armed", "board_contract_ok"):
        if not isinstance(getattr(ctx, flag), bool):
            return Verdict.UNKNOWN, EINVAL, 0
    if not isinstance(ctx.node_status, str) or \
            not isinstance(ctx.claimed_compatible, str):
        return Verdict.UNKNOWN, EINVAL, 0
    if not all(callable(f) for f in (read_id, power_up, power_down)):
        return Verdict.UNKNOWN, EINVAL, 0

    # Gate 1: nunca reivindicar o compatible compartilhado.
    if ctx.claimed_compatible != FOCAL_COMPATIBLE:
        return Verdict.UNKNOWN, ENODEV, 0

    # Gate 2: estado atual da arvore -- disabled e/ou sem autorizacao
    # de enable => probe nem tenta. E o comportamento de hoje.
    if ctx.node_status != "okay" or not ctx.enable_authorized:
        return Verdict.UNKNOWN, ENODEV, 0

    # Gate 3: contrato de placa (validado pelo esqueleto atual).
    if not ctx.board_contract_ok:
        return Verdict.UNKNOWN, EINVAL, 0

    # Gate 4: IRQ de storm nunca armada durante a identificacao.
    if ctx.irq_armed:
        return Verdict.UNKNOWN, ENODEV, 0

    # Gate 5: sem descritor vendor provado, zero transacao SPI.
    if validate_descriptor(desc):
        return Verdict.UNKNOWN, ENODEV, 0

    # Daqui em diante o power sobe; toda falha desce o power.
    powered = False
    try:
        power_up(desc.power_steps)
        powered = True
        raw = read_id(desc)          # exatamente UMA transacao
    except Exception:
        # power_up pode ter subido parcialmente antes de falhar:
        # estado desconhecido => tenta power-down sempre.  Falha
        # do proprio power-down nao muda o veredito fail-closed.
        try:
            power_down()
        except Exception:
            pass
        return Verdict.UNKNOWN, ENODEV, 1 if powered else 0

    def fail(verdict):
        try:
            power_down()
        except Exception:
            pass
        return verdict, ENODEV, 1

    if not isinstance(raw, (bytes, bytearray)):
        return fail(Verdict.UNKNOWN)
    raw = bytes(raw)
    if len(raw) != desc.read_len:
        return fail(Verdict.UNKNOWN)
    if all(b == 0x00 for b in raw) or all(b == 0xFF for b in raw):
        # Header zerado e a assinatura da storm no 6.6; FF e bus
        # flutuando. Nenhum dos dois prova chip nenhum.
        return fail(Verdict.UNKNOWN)
    value = int.from_bytes(raw, desc.byte_order)
    if value & desc.mask != desc.expected:
        return fail(Verdict.NOT_FOCAL)
    # Unico sucesso: power fica de pe, dono e o driver FocalTech.
    return Verdict.FOCAL_MATCH, 0, 1
