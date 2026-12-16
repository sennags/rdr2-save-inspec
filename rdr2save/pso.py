"""Leitura dos blocos PSO de uma seção do save em claro (etapa 5).

Cada seção do contêiner RSAV (CODE, S000...) é um arquivo PSO da RAGE:

- PSIN: os dados, divididos em blocos;
- PMAP: a lista desses blocos (tipo, offset e tamanho de cada um) e qual é a raiz;
- PSCH: o esquema, com as estruturas (membros com hash, tipo e offset) e os enums.

Os nomes das estruturas e dos membros só existem como hash de 32 bits. Por isso o
"caminho" de um campo é feito de hashes em hex, por exemplo
``S000:0a0b0c0d.01020304.05060708`` (exemplo inventado). O layout e os tipos estão em docs/FORMATO.md,
seção "Esquema PSO", cada item marcado CONFIRMADO ou HIPÓTESE.

Este módulo só lê bytes já descriptografados. Ele não abre arquivos nem imprime bytes.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

from rdr2save.crypto import Secao

# --- tipos de membro ----------------------------------------------------------------

BOOL, S8, U8, S16, U16, S32, U32, F32 = 0, 1, 2, 3, 4, 5, 6, 7
VEC2, VEC3, VEC4 = 8, 9, 10
STRING, STRUCT, ARRAY, ENUM, FLAGS, MAP = 11, 12, 13, 14, 15, 16
VEC3A, VEC4A = 20, 21
U64, S64 = 31, 32
T19, T36 = 19, 36          # 16 bytes, significado desconhecido (lidos como 4 x f32)
SUB_HASH = (7, 8, 11)      # strings guardadas como hash de 32 bits

NOMES_TIPO = {
    BOOL: "bool", S8: "s8", U8: "u8", S16: "s16", U16: "u16", S32: "s32", U32: "u32",
    F32: "f32", VEC2: "vec2", VEC3: "vec3", VEC4: "vec4", STRING: "string",
    STRUCT: "struct", ARRAY: "array", ENUM: "enum", FLAGS: "flags", MAP: "map",
    VEC3A: "vec3a", VEC4A: "vec4a", U64: "u64", S64: "s64", T19: "t19", T36: "t36",
}

# formato struct (big-endian) e tamanho de cada tipo escalar
_ESCALARES = {
    BOOL: (">B", 1), S8: (">b", 1), U8: (">B", 1), S16: (">h", 2), U16: (">H", 2),
    S32: (">i", 4), U32: (">I", 4), F32: (">f", 4), U64: (">Q", 8), S64: (">q", 8),
    T19: (">4f", 16), T36: (">4f", 16),
    VEC2: (">2f", 8), VEC3: (">3f", 16), VEC4: (">4f", 16), VEC3A: (">3f", 16), VEC4A: (">4f", 16),
}

HASH_ELEMENTO = 0x100     # membro "anônimo" que descreve o elemento de um array ou mapa
TAM_PONTEIRO = 8
NULO = 0xFFF              # índice de bloco usado como ponteiro nulo


class PsoInvalido(ValueError):
    """O PSO não tem a estrutura esperada."""


# --- esquema ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Membro:
    hash: int
    tipo: int
    sub: int
    offset: int
    ref: int


@dataclass
class Estrutura:
    hash: int
    tamanho: int
    membros: list[Membro]      # inclui os membros de elemento (hash 0x100), na ordem do esquema


@dataclass
class Enum:
    hash: int
    valores: dict[int, int]    # valor -> hash do nome


@dataclass(frozen=True)
class Bloco:
    indice: int                # 1, 2, 3... (é assim que os ponteiros se referem a ele)
    hash: int                  # hash da estrutura, ou o tipo escalar quando < 0x100
    offset: int                # relativo ao início do PSIN
    tamanho: int


@dataclass
class Pso:
    nome: str                  # nome da seção (CODE, S000...)
    psin: bytes                # o chunk PSIN inteiro, a partir da tag
    base: int                  # offset absoluto do PSIN no arquivo
    raiz: int                  # índice do bloco raiz
    blocos: list[Bloco]
    estruturas: dict[int, Estrutura]
    enums: dict[int, Enum]

    def bloco(self, indice: int) -> Bloco:
        if not 1 <= indice <= len(self.blocos):
            raise PsoInvalido(f"{self.nome}: bloco {indice} inexistente")
        return self.blocos[indice - 1]


def _u32(b: bytes, o: int) -> int:
    return struct.unpack_from(">I", b, o)[0]


def ler_esquema(tp: bytes, offset: int, tamanho: int) -> tuple[dict[int, Estrutura], dict[int, Enum]]:
    """PSCH: u32 contagem, índice (hash, offset) e, em cada offset, uma estrutura ou um enum."""
    n = _u32(tp, offset + 8)
    if 12 + 8 * n > tamanho:
        raise PsoInvalido("índice do PSCH maior que o bloco")
    estruturas, enums = {}, {}
    for i in range(n):
        h, off = struct.unpack_from(">II", tp, offset + 12 + 8 * i)
        o = offset + off
        x = _u32(tp, o)
        tipo = x >> 24
        if tipo == 0:
            cont, tam, extra = x & 0xFFFF, _u32(tp, o + 4), _u32(tp, o + 8)
            o += 12 + (4 if extra else 0)
            membros = []
            for j in range(cont):
                mh, tipo_m, sub, off16, ref = struct.unpack_from(">IBBHI", tp, o + 12 * j)
                # os 2 bits altos do byte de subtipo estendem o offset (estruturas > 64 KiB)
                membros.append(Membro(mh, tipo_m, sub & 0x3F, off16 | (sub >> 6) << 16, ref))
            estruturas[h] = Estrutura(h, tam, membros)
        elif tipo == 1:
            cont = x & 0xFFFFFF
            pares = [struct.unpack_from(">Ii", tp, o + 12 + 8 * j) for j in range(cont)]
            enums[h] = Enum(h, {v: nh for nh, v in pares})
        else:
            raise PsoInvalido(f"elemento do PSCH de tipo desconhecido ({tipo})")
    return estruturas, enums


def ler_pso(tp: bytes, secao: Secao) -> Pso:
    """Monta o Pso de uma seção a partir do texto plano (saída de crypto.descriptografar)."""
    psin, pmap, psch = secao.chunk("PSIN"), secao.chunk("PMAP"), secao.chunk("PSCH")
    if not (psin and pmap and psch):
        raise PsoInvalido(f"{secao.nome}: faltam blocos PSIN, PMAP ou PSCH")
    # PMAP: tag, tamanho, u32 raiz, u32 zero, u16 contagem, 6 bytes 0x70, entradas de 16 bytes
    raiz, cont = _u32(tp, pmap.offset + 8), struct.unpack_from(">H", tp, pmap.offset + 16)[0]
    if 24 + 16 * cont > pmap.tamanho:
        raise PsoInvalido(f"{secao.nome}: PMAP com mais entradas do que cabe")
    blocos = []
    for i in range(cont):
        h, off, _zero, tam = struct.unpack_from(">IIII", tp, pmap.offset + 24 + 16 * i)
        if off + tam > psin.tamanho:
            raise PsoInvalido(f"{secao.nome}: bloco {i + 1} passa do fim do PSIN")
        blocos.append(Bloco(i + 1, h, off, tam))
    if not 1 <= raiz <= cont:
        raise PsoInvalido(f"{secao.nome}: raiz {raiz} fora do PMAP")
    estruturas, enums = ler_esquema(tp, psch.offset, psch.tamanho)
    return Pso(secao.nome, tp[psin.offset:psin.offset + psin.tamanho], psin.offset,
               raiz, blocos, estruturas, enums)


# --- campos ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Campo:
    caminho: str               # ex. inventado: "S000:0a0b0c0d.01020304[3].05060708"
    tipo: str                  # nome do tipo (s32, f32, bool, hash, enum...)
    offset: int                # absoluto, no arquivo em claro
    tamanho: int
    valor: object


@dataclass
class Leitura:
    """Resultado de percorrer um PSO a partir da raiz."""
    campos: list[Campo] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    cobertos: bytearray = field(default_factory=bytearray)   # 1 por byte do PSIN coberto por um campo


def _decodificar_ponteiro(psin: bytes, o: int) -> tuple[int, int]:
    """(bloco, offset no bloco) de um ponteiro de 8 bytes (duas palavras u32 BE).

    1ª palavra: bloco nos 12 bits baixos e os 12 bits baixos do offset nos bits 20-31.
    2ª palavra: o resto do offset, deslocado 12 bits para a esquerda (offset & ~0xFFF) << 12.
    Bloco 0 ou 0xFFF é ponteiro nulo."""
    w0, w1 = struct.unpack_from(">II", psin, o)
    return w0 & 0xFFF, (w0 >> 20) + (w1 >> 12)


class _Leitor:
    def __init__(self, pso: Pso):
        self.pso = pso
        self.r = Leitura(cobertos=bytearray(len(pso.psin)))
        self.visitados: set[tuple[int, int]] = set()

    # -- utilidades
    def aviso(self, msg: str) -> None:
        if len(self.r.avisos) < 200:
            self.r.avisos.append(msg)

    def emitir(self, caminho: str, tipo: str, o: int, tam: int, valor: object) -> None:
        if o + tam > len(self.pso.psin):
            self.aviso(f"{caminho}: campo passa do fim do PSIN")
            return
        self.r.campos.append(Campo(caminho, tipo, self.pso.base + o, tam, valor))
        self.r.cobertos[o:o + tam] = b"\x01" * tam

    def bloco_de(self, ptr_o: int, caminho: str) -> tuple[Bloco, int] | None:
        indice, off = _decodificar_ponteiro(self.pso.psin, ptr_o)
        if indice in (0, NULO):
            return None     # ponteiro nulo
        if indice > len(self.pso.blocos):
            self.aviso(f"{caminho}: ponteiro para bloco {indice} inexistente")
            return None
        b = self.pso.bloco(indice)
        if off > b.tamanho:
            self.aviso(f"{caminho}: ponteiro além do fim do bloco {indice}")
            return None
        return b, off

    def tamanho_elemento(self, m: Membro) -> int | None:
        if m.tipo in _ESCALARES:
            return _ESCALARES[m.tipo][1]
        if m.tipo == STRUCT and m.sub == 0:
            e = self.pso.estruturas.get(m.ref)
            return e.tamanho if e else None
        if m.tipo == STRUCT:
            return TAM_PONTEIRO
        if m.tipo in (ENUM, FLAGS):
            return {0: 1, 1: 4, 2: 2, 3: 1}.get(m.sub, 4)
        if m.tipo == STRING:
            if m.sub == 0:
                return m.ref >> 16
            return 4 if m.sub in SUB_HASH else TAM_PONTEIRO
        return None

    # -- percurso
    def estrutura(self, h: int, o: int, caminho: str, profundidade: int = 0) -> None:
        e = self.pso.estruturas.get(h)
        if e is None:
            self.aviso(f"{caminho}: estrutura {h:08x} fora do esquema")
            return
        if profundidade > 40:
            self.aviso(f"{caminho}: profundidade excessiva")
            return
        for i, m in enumerate(e.membros):
            if m.hash == HASH_ELEMENTO:
                continue
            self.membro(e, i, m, o + m.offset, f"{caminho}.{m.hash:08x}", profundidade)

    def membro(self, e: Estrutura, i: int, m: Membro, o: int, caminho: str, prof: int) -> None:
        psin = self.pso.psin
        if m.tipo in _ESCALARES:
            fmt, tam = _ESCALARES[m.tipo]
            v = struct.unpack_from(fmt, psin, o)
            v = v[0] if len(v) == 1 else [round(x, 6) for x in v]
            if m.tipo == F32:
                v = round(v, 6)
            self.emitir(caminho, NOMES_TIPO[m.tipo], o, tam, v)
        elif m.tipo == STRUCT:
            if m.sub == 0:
                self.estrutura(m.ref, o, caminho, prof + 1)
            else:
                self.ponteiro_estrutura(m, o, caminho, prof)
        elif m.tipo == ENUM or m.tipo == FLAGS:
            tam = self.tamanho_elemento(m)
            v = int.from_bytes(psin[o:o + tam], "big", signed=(m.tipo == ENUM and tam > 1))
            self.emitir(caminho, NOMES_TIPO[m.tipo], o, tam, v)
        elif m.tipo == STRING:
            self.string(m, o, caminho)
        elif m.tipo == ARRAY:
            self.array(e, m, o, caminho, prof)
        elif m.tipo == MAP:
            self.mapa(m, o, caminho, prof)
        else:
            self.aviso(f"{caminho}: tipo {m.tipo} desconhecido")

    def string(self, m: Membro, o: int, caminho: str) -> None:
        psin = self.pso.psin
        if m.sub == 0:
            n = m.ref >> 16
            txt = psin[o:o + n].split(b"\0", 1)[0].decode("latin-1")
            self.emitir(caminho, "texto", o, n, txt)
        elif m.sub in SUB_HASH:
            self.emitir(caminho, "hash", o, 4, f"{_u32(psin, o):08x}")
        else:
            self.emitir(caminho, f"string_ptr{m.sub}", o, TAM_PONTEIRO, None)

    def ponteiro_estrutura(self, m: Membro, o: int, caminho: str, prof: int) -> None:
        alvo = self.bloco_de(o, caminho)
        self.r.cobertos[o:o + TAM_PONTEIRO] = b"\x01" * TAM_PONTEIRO
        if alvo is None:
            return
        b, off = alvo
        h = m.ref or b.hash
        chave = (b.indice, off)
        if chave in self.visitados:
            return
        self.visitados.add(chave)
        self.estrutura(h, b.offset + off, f"{caminho}>{h:08x}", prof + 1)

    def mapa(self, m: Membro, o: int, caminho: str, prof: int) -> None:
        """Mapa: ponteiro em +8 e contagem u16 em +16 (24 bytes). Os pares ficam num bloco
        cuja estrutura (hash 0x100 no esquema) tem a chave e o valor como membros."""
        n = struct.unpack_from(">H", self.pso.psin, o + 16)[0]
        self.r.cobertos[o:o + 24] = b"\x01" * 24
        if n == 0:
            return
        alvo = self.bloco_de(o + 8, caminho)
        if alvo is None:
            return
        b, off = alvo
        par = self.pso.estruturas.get(b.hash)
        if par is None or not par.tamanho or off + n * par.tamanho > b.tamanho:
            self.aviso(f"{caminho}: mapa com bloco de pares fora do esperado")
            return
        for k in range(n):
            self.estrutura(b.hash, b.offset + off + k * par.tamanho, f"{caminho}{{{k}}}", prof + 1)

    def array(self, e: Estrutura, m: Membro, o: int, caminho: str, prof: int) -> None:
        idx = m.ref & 0xFFFF
        if idx >= len(e.membros):
            self.aviso(f"{caminho}: array sem descrição de elemento")
            return
        el = e.membros[idx]
        if m.sub in (1, 4):                     # array fixo, dentro da própria estrutura
            n, inicio = m.ref >> 16, o
        elif m.sub in (0, 5):                   # atArray: ponteiro + contagem
            if m.sub == 0:
                n = struct.unpack_from(">H", self.pso.psin, o + 8)[0]
            else:
                n = _u32(self.pso.psin, o + 8)
            self.r.cobertos[o:o + 16] = b"\x01" * 16
        else:
            self.aviso(f"{caminho}: array de subtipo {m.sub} ainda não decodificado")
            return
        if n == 0:
            return
        tam_el = self.tamanho_elemento(el)
        if not tam_el:
            self.aviso(f"{caminho}: elemento de tamanho desconhecido (tipo {el.tipo})")
            return
        if m.sub in (0, 5):
            alvo = self.bloco_de(o, caminho)
            if alvo is None:
                return
            b, off = alvo
            if off + n * tam_el > b.tamanho:
                self.aviso(f"{caminho}: array de {n} elementos passa do fim do bloco {b.indice}")
                return
            inicio = b.offset + off
        for k in range(n):
            self.membro(e, idx, el, inicio + k * tam_el, f"{caminho}[{k}]", prof + 1)


def campos(pso: Pso) -> Leitura:
    """Percorre o PSO a partir da raiz e devolve os campos folha com tipo, offset e valor."""
    lt = _Leitor(pso)
    raiz = pso.bloco(pso.raiz)
    lt.visitados.add((raiz.indice, 0))
    lt.estrutura(raiz.hash, raiz.offset, f"{pso.nome}:{raiz.hash:08x}")
    return lt.r


def localizar(pso: Pso, offset_abs: int) -> str:
    """Descreve um offset absoluto do PSIN por bloco e posição (para bytes sem campo)."""
    o = offset_abs - pso.base
    for b in pso.blocos:
        if b.offset <= o < b.offset + b.tamanho:
            rel = o - b.offset
            e = pso.estruturas.get(b.hash)
            if e and e.tamanho:
                return f"{pso.nome}:bloco{b.indice}({b.hash:08x})[{rel // e.tamanho}]+0x{rel % e.tamanho:x}"
            return f"{pso.nome}:bloco{b.indice}({b.hash:08x})+0x{rel:x}"
    return f"{pso.nome}:psin+0x{o:x}"
