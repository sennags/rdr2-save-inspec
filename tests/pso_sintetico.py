"""Montagem de saves sintéticos com PSO de verdade (PSIN, PMAP, PSCH), para os testes da
etapa 5. Nada aqui vem de um save real: hashes, tipos e valores são inventados."""

from __future__ import annotations

import struct

from rdr2save import crypto, pso

# hashes inventados
RAIZ, FILHA, PAR = 0xA0000001, 0xA0000002, 0x100
CONTADOR, RUIDO, FLAG, PTR_FILHA, LISTA, FIXO, NOME, ESTADO, MAPA, GRANDE = (
    0x11111111, 0x22222222, 0x33333333, 0x44444444, 0x55555555,
    0x66666666, 0x77777777, 0x88888888, 0x99999999, 0x12121212)
F_VALOR, F_PESO = 0xB1111111, 0xB2222222
ENUM_ESTADO = 0xE0000001
TAM_RAIZ = 0x10000 + 0x20      # maior que 64 KiB: exige o bit extra de offset do esquema
OFF_GRANDE = 0x10008           # membro além de 64 KiB


def ponteiro(bloco: int, off: int) -> bytes:
    """Mesma codificação dos saves: 12 bits baixos do offset na 1ª palavra, o resto na 2ª."""
    return struct.pack(">II", (off & 0xFFF) << 20 | bloco, (off & ~0xFFF) << 12)


def membro(h: int, tipo: int, off: int, sub: int = 0, ref: int = 0) -> bytes:
    sub |= (off >> 16) << 6
    return struct.pack(">IBBHI", h, tipo, sub, off & 0xFFFF, ref)


def esquema() -> dict[int, tuple[int, list[bytes]]]:
    raiz = [
        membro(CONTADOR, pso.S32, 0x08),
        membro(RUIDO, pso.F32, 0x0C),
        membro(FLAG, pso.BOOL, 0x10),
        membro(PTR_FILHA, pso.STRUCT, 0x18, sub=3, ref=FILHA),
        membro(PAR, pso.U32, 0),                                  # índice 4: elemento de LISTA
        membro(LISTA, pso.ARRAY, 0x20, sub=0, ref=4),
        membro(PAR, pso.U16, 0),                                  # índice 6: elemento de FIXO
        membro(FIXO, pso.ARRAY, 0x30, sub=1, ref=(3 << 16) | 6),
        membro(NOME, pso.STRING, 0x38, sub=7),
        membro(ESTADO, pso.ENUM, 0x3C, sub=1, ref=ENUM_ESTADO),
        membro(MAPA, pso.MAP, 0x40, sub=1, ref=(11 << 16) | 12),
        membro(PAR, pso.STRING, 0, sub=7),                       # índice 11: chave do mapa
        membro(PAR, pso.U32, 0),                                  # índice 12: valor do mapa
        membro(GRANDE, pso.S32, OFF_GRANDE),
    ]
    filha = [membro(F_VALOR, pso.U32, 0x08), membro(F_PESO, pso.F32, 0x0C)]
    par = [membro(0xC1111111, pso.STRING, 0, sub=7), membro(0xC2222222, pso.U32, 4)]
    return {RAIZ: (TAM_RAIZ, raiz), FILHA: (0x10, filha), PAR: (8, par)}


def _psch(estruturas: dict[int, tuple[int, list[bytes]]], enums: dict[int, dict[int, int]]) -> bytes:
    corpos, indice = [], []
    off = 12 + 8 * (len(estruturas) + len(enums))
    for h, (tam, membros) in estruturas.items():
        corpo = struct.pack(">III", len(membros), tam, 0) + b"".join(membros)
        indice.append(struct.pack(">II", h, off))
        corpos.append(corpo)
        off += len(corpo)
    for h, valores in enums.items():
        corpo = struct.pack(">III", 1 << 24 | len(valores), 0, 0) + b"".join(
            struct.pack(">Ii", nh, v) for v, nh in valores.items())
        indice.append(struct.pack(">II", h, off))
        corpos.append(corpo)
        off += len(corpo)
    corpo = struct.pack(">I", len(indice)) + b"".join(indice) + b"".join(corpos)
    return b"PSCH" + struct.pack(">I", 8 + len(corpo)) + corpo


def secao(blocos: list[tuple[int, bytes]], raiz: int, estruturas=None, enums=None) -> bytes:
    """Bloco PSO completo: PSIN com os blocos, PMAP, PSCH, PSIG e CHKS, completado com 'p'."""
    estruturas = esquema() if estruturas is None else estruturas
    enums = {ENUM_ESTADO: {0: 0xD0000000, 1: 0xD0000001, 2: 0xD0000002}} if enums is None else enums
    dados, entradas = b"", []
    for h, conteudo in blocos:
        off = 16 + len(dados)
        entradas.append(struct.pack(">IIII", h, off, 0, len(conteudo)))
        dados += conteudo + b"\0" * (-len(conteudo) % 16)
    psin = b"PSIN" + struct.pack(">I", 16 + len(dados)) + b"p" * 8 + dados
    pmap_corpo = struct.pack(">IIH", raiz, 0, len(blocos)) + b"p" * 6 + b"".join(entradas)
    pmap = b"PMAP" + struct.pack(">I", 8 + len(pmap_corpo)) + pmap_corpo
    psch = _psch(estruturas, enums)
    psig = b"PSIG" + struct.pack(">I", 0x1C) + bytes(0x14)
    corpo = psin + pmap + psch + psig
    chks = b"CHKS" + struct.pack(">III", 0x14, len(corpo) + 0x14, 0x12345678) + b"yppp"
    bloco = corpo + chks
    return bloco + b"p" * (-len(bloco) % 16)


def blocos_padrao(contador=3, ruido=0.5, flag=0, lista=(10, 20, 30, 40), fixo=(1, 2, 3),
                  valor_filha=7, estado=1, grande=-5, mapa=((0xABCD0001, 9),), lixo=0) -> list[tuple[int, bytes]]:
    """Raiz (bloco 1), filha (bloco 2), u32 da LISTA (bloco 3, depois de 0x1000 bytes, para
    exigir as duas palavras do ponteiro) e pares do mapa (bloco 4)."""
    raiz = bytearray(TAM_RAIZ)
    raiz[0:8] = lixo.to_bytes(8, "big")            # cabeçalho da estrutura: fora de campo
    struct.pack_into(">i", raiz, 0x08, contador)
    struct.pack_into(">f", raiz, 0x0C, ruido)
    raiz[0x10] = flag
    raiz[0x18:0x20] = ponteiro(2, 0)
    raiz[0x20:0x28] = ponteiro(3, 0x1000)
    struct.pack_into(">HH", raiz, 0x28, len(lista), len(lista))
    struct.pack_into(">3H", raiz, 0x30, *fixo)
    struct.pack_into(">I", raiz, 0x38, 0xFEEDF00D)
    struct.pack_into(">i", raiz, 0x3C, estado)
    raiz[0x48:0x50] = ponteiro(4, 0)
    struct.pack_into(">H", raiz, 0x50, len(mapa))
    struct.pack_into(">i", raiz, OFF_GRANDE, grande)
    filha = bytes(8) + struct.pack(">If", valor_filha, 1.5)
    u32s = bytes(0x1000) + b"".join(struct.pack(">I", v) for v in lista)
    pares = b"".join(struct.pack(">II", k, v) for k, v in mapa)
    return [(RAIZ, bytes(raiz)), (FILHA, filha), (pso.U32, u32s), (PAR, pares)]


def texto_plano(secoes: list[bytes]) -> bytes:
    """Arquivo inteiro em claro: cabeçalho de 0x110 bytes + RSAV + CODE + S000...."""
    n = len(secoes) - 1
    off = (crypto.OFF_TABELA + 16 * n + 15) // 16 * 16
    corpo, entradas, offsets = b"", [], []
    for i, b in enumerate(secoes):
        nome, fim = (b"CODE", b"ENDC") if i == 0 else (f"S{i - 1:03d}".encode(), b"ENDS")
        offsets.append(off + len(corpo))
        corpo += nome + bytes(12) + b + fim + bytes(12)
    for i in range(1, len(secoes)):
        entradas.append(struct.pack("<IIII", 0x1000 + i, 0, offsets[i], len(secoes[i])))
    rsav = b"RSAV" + struct.pack("<IIII", 3, offsets[0], len(secoes[0]), n) + b"".join(entradas)
    rsav += bytes(off - len(rsav))
    cabecalho = (b"\x00\x00\x00\x04" + "Teste (1.0%) - 01/02/26 10:00:00".encode("utf-16-le")).ljust(0x110, b"\x00")
    return cabecalho + rsav + corpo


def save(code: dict | None = None, s000: dict | None = None) -> bytes:
    """Save em claro com duas seções (CODE e S000) montadas por blocos_padrao(**kwargs)."""
    return texto_plano([secao(blocos_padrao(**(code or {})), 1), secao(blocos_padrao(**(s000 or {})), 1)])
