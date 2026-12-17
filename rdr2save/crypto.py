"""Descriptografia do corpo dos saves SRDR3* e leitura do contêiner RSAV (etapa 4).

Uso:
    python -m rdr2save.crypto <save> [--chave keys/rdr2_pc.key] [--dump dumps/]

- O corpo (0x110 até o fim) é AES-256 em modo ECB, com a mesma chave em todos os saves.
- A chave fica em keys/ (ignorado pelo git) e nunca é impressa nem gravada em outro
  lugar. Ela vem do RDR2.exe de quem usa (docs/FORMATO.md, seção "Spike"); este módulo
  só a carrega e a valida pelo texto plano conhecido: a chave certa cifra 16 bytes zero
  no "bloco Z", o bloco mais frequente do corpo, lido do próprio save.
- O texto plano começa com a marca RSAV e uma tabela de seções (CODE, S000, S001...).
  Cada seção é um arquivo PSO da RAGE (PSIN, PMAP, PSCH, PSIG, CHKS), sem compressão.
- --dump grava o save com o corpo em claro em dumps/ (ignorado pelo git). A escrita passa
  por validar_destino (regra 1). O resumo impresso traz só offsets, tamanhos e contagens.
"""

from __future__ import annotations

import argparse
import collections
import hmac
import json
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from rdr2save.analise import entropia
from rdr2save.copiar_amostras import RAIZ_PROJETO, protecoes_locais, validar_destino

INICIO_CORPO = 0x110
BLOCO = 16
TAM_CHAVE = 32
PASTA_CHAVES = RAIZ_PROJETO / "keys"
CHAVE_PADRAO = PASTA_CHAVES / "rdr2_pc.key"
PASTA_DUMPS = RAIZ_PROJETO / "dumps"

MARCA_RSAV = b"RSAV"
TAM_ENTRADA = 16          # entrada da tabela de seções: hash, zero, offset, tamanho (u32 LE)
OFF_TABELA = 0x14         # a tabela começa 0x14 bytes depois da marca RSAV
TAM_MARCA_SECAO = 16      # "CODE"/"S000"... e "ENDC"/"ENDS", cada uma com 12 bytes zero
ORDEM_PSO = ("PSIN", "PMAP", "PSCH", "PSIG", "CHKS")
TAM_CHKS = 0x14
PREENCHIMENTO = 0x70      # 'p': completa a seção até múltiplo de 16
_NOME_SECAO = re.compile(rb"CODE|S\d{3}")


class ChaveAusente(FileNotFoundError):
    """Não há chave em keys/ (rode o localizador da etapa 4)."""


class ChaveInvalida(ValueError):
    """O arquivo de chave existe, mas não tem o tamanho de uma chave AES-256."""


class FormatoInesperado(ValueError):
    """O arquivo não tem a estrutura esperada (ou a chave está errada)."""


# --- chave -------------------------------------------------------------------

def carregar_chave(caminho: Path = CHAVE_PADRAO) -> bytes:
    if not caminho.is_file():
        raise ChaveAusente(f"chave não encontrada em {caminho} (regra 5 do CLAUDE.md: a chave vem do RDR2.exe de quem usa)")
    with open(caminho, "rb") as f:
        chave = f.read()
    if len(chave) != TAM_CHAVE:
        raise ChaveInvalida(f"a chave precisa ter {TAM_CHAVE} bytes; o arquivo tem {len(chave)}")
    return chave


def _aes(chave: bytes) -> Cipher:
    return Cipher(algorithms.AES(chave), modes.ECB())


def cifrar_zeros(chave: bytes) -> bytes:
    """Cifra de 16 bytes zero com `chave`: deve ser igual ao bloco Z do save."""
    return _aes(chave).encryptor().update(bytes(BLOCO))


def blocos_mais_comuns(dados: bytes, n: int = 2) -> list[bytes]:
    """Os `n` blocos cifrados mais frequentes do corpo (alinhados a 16 bytes)."""
    cont = collections.Counter(dados[i:i + BLOCO] for i in range(INICIO_CORPO, len(dados) - BLOCO + 1, BLOCO))
    return [b for b, _ in cont.most_common(n)]


def bloco_z(dados: bytes) -> bytes:
    """O bloco cifrado mais frequente do corpo (a cifra de 16 bytes zero)."""
    return blocos_mais_comuns(dados, 1)[0]


def chave_valida(chave: bytes, dados: bytes) -> bool:
    """A chave cifra 16 bytes zero exatamente no bloco Z deste save."""
    if len(chave) != TAM_CHAVE:
        return False
    return hmac.compare_digest(cifrar_zeros(chave), bloco_z(dados))


# --- descriptografia ---------------------------------------------------------

def descriptografar(dados: bytes, chave: bytes) -> bytes:
    """Devolve o arquivo inteiro com o corpo em claro (o cabeçalho até 0x110 não muda)."""
    if len(dados) < INICIO_CORPO + BLOCO or len(dados) % BLOCO:
        raise FormatoInesperado("tamanho incompatível com o formato (precisa ser múltiplo de 16)")
    return dados[:INICIO_CORPO] + _aes(chave).decryptor().update(dados[INICIO_CORPO:])


# --- contêiner RSAV ----------------------------------------------------------

@dataclass
class Chunk:
    tag: str
    offset: int       # absoluto, no arquivo
    tamanho: int      # inclui os 8 bytes de tag e tamanho


@dataclass
class Secao:
    nome: str                 # CODE, S000, S001...
    hash: int | None          # hash da estrutura raiz (a seção CODE não tem)
    offset: int               # absoluto: onde está a marca da seção
    tamanho: int              # tamanho do bloco PSO (sem as marcas de início e fim)
    chunks: list[Chunk] = field(default_factory=list)
    marca_fim: str = ""

    @property
    def inicio_pso(self) -> int:
        return self.offset + TAM_MARCA_SECAO

    @property
    def fim_pso(self) -> int:
        return self.inicio_pso + self.tamanho

    def chunk(self, tag: str) -> Chunk | None:
        return next((c for c in self.chunks if c.tag == tag), None)


@dataclass
class Rsav:
    versao: int
    secoes: list[Secao]


def _ler_chunks(tp: bytes, inicio: int, fim: int) -> list[Chunk]:
    chunks, o = [], inicio
    while o + 8 <= fim:
        tag = tp[o:o + 4]
        if not re.fullmatch(rb"[A-Z]{4}", tag):
            break
        tam = struct.unpack_from(">I", tp, o + 4)[0]
        chunks.append(Chunk(tag.decode("ascii"), o, tam))
        if tag == b"CHKS" or tam < 8:
            break
        o += tam
    return chunks


def ler_rsav(tp: bytes) -> Rsav:
    """Lê a tabela de seções do texto plano (arquivo inteiro, saída de descriptografar)."""
    base = INICIO_CORPO
    if tp[base:base + 4] != MARCA_RSAV:
        raise FormatoInesperado("marca RSAV ausente em 0x110 (chave errada ou outro formato)")
    versao, off_code, tam_code, n = struct.unpack_from("<IIII", tp, base + 4)
    if n > 1000 or base + OFF_TABELA + n * TAM_ENTRADA > len(tp):
        raise FormatoInesperado("tabela de seções fora do arquivo")
    entradas = [(None, off_code, tam_code)]
    for i in range(n):
        h, _zero, off, tam = struct.unpack_from("<IIII", tp, base + OFF_TABELA + TAM_ENTRADA * i)
        entradas.append((h, off, tam))

    secoes = []
    for h, off, tam in entradas:
        o = base + off
        if o + TAM_MARCA_SECAO + tam + TAM_MARCA_SECAO > len(tp):
            raise FormatoInesperado(f"seção em 0x{o:x} passa do fim do arquivo")
        nome = tp[o:o + 4].decode("ascii", errors="replace")
        s = Secao(nome=nome, hash=h, offset=o, tamanho=tam)
        s.chunks = _ler_chunks(tp, s.inicio_pso, s.fim_pso)
        s.marca_fim = tp[s.fim_pso:s.fim_pso + 4].decode("ascii", errors="replace")
        secoes.append(s)
    return Rsav(versao=versao, secoes=secoes)


def verificar_estrutura(tp: bytes) -> list[str]:
    """Confere o contêiner inteiro. Devolve a lista de problemas (vazia = tudo certo).

    As mensagens trazem só nomes, offsets e tamanhos, nunca bytes do save.
    """
    try:
        rsav = ler_rsav(tp)
    except FormatoInesperado as e:
        return [str(e)]
    problemas = []
    esperado = rsav.secoes[0].offset if rsav.secoes else None
    for i, s in enumerate(rsav.secoes):
        onde = f"seção {i} ({s.nome}, 0x{s.offset:x})"
        if s.offset % BLOCO or s.tamanho % BLOCO:
            problemas.append(f"{onde}: offset ou tamanho não múltiplo de 16")
        if s.offset != esperado:
            problemas.append(f"{onde}: não começa logo depois da seção anterior")
        if not _NOME_SECAO.fullmatch(tp[s.offset:s.offset + 4]) or any(tp[s.offset + 4:s.offset + 16]):
            problemas.append(f"{onde}: marca de início inesperada")
        nome_esperado = "CODE" if i == 0 else f"S{i - 1:03d}"
        if s.nome != nome_esperado:
            problemas.append(f"{onde}: esperava {nome_esperado}")
        fim_esperado = "ENDC" if i == 0 else "ENDS"
        if s.marca_fim != fim_esperado or any(tp[s.fim_pso + 4:s.fim_pso + 16]):
            problemas.append(f"{onde}: marca de fim inesperada (esperava {fim_esperado})")
        tags = tuple(c.tag for c in s.chunks)
        if tags != ORDEM_PSO:
            problemas.append(f"{onde}: blocos PSO fora da ordem esperada: {tags}")
        elif s.chunks[0].offset != s.inicio_pso:
            problemas.append(f"{onde}: PSIN não está no início da seção")
        else:
            if any(b != PREENCHIMENTO for b in tp[s.inicio_pso + 8:s.inicio_pso + 16]):
                problemas.append(f"{onde}: PSIN sem os 8 bytes de preenchimento depois do cabeçalho")
            chks = s.chunk("CHKS")
            fim_chks = chks.offset + chks.tamanho
            coberto = struct.unpack_from(">I", tp, chks.offset + 8)[0]
            if chks.tamanho != TAM_CHKS:
                problemas.append(f"{onde}: rodapé CHKS com tamanho {chks.tamanho}")
            if coberto != fim_chks - s.inicio_pso:
                problemas.append(f"{onde}: CHKS cobre {coberto} bytes, esperava {fim_chks - s.inicio_pso}")
            if fim_chks > s.fim_pso or any(b != PREENCHIMENTO for b in tp[fim_chks:s.fim_pso]):
                problemas.append(f"{onde}: preenchimento depois do CHKS inesperado")
        esperado = s.fim_pso + TAM_MARCA_SECAO
    if esperado != len(tp):
        problemas.append(f"a última seção termina em 0x{esperado:x}, mas o arquivo tem 0x{len(tp):x} bytes")
    return problemas


def resumo(tp: bytes) -> dict:
    """Resumo sem bytes do save: versão, seções, blocos PSO, entropia e problemas."""
    rsav = ler_rsav(tp)
    psins = [s.chunk("PSIN") for s in rsav.secoes if s.chunk("PSIN")]
    return {
        "marca": MARCA_RSAV.decode(),
        "versao": rsav.versao,
        "secoes": [
            {"nome": s.nome, "offset": f"0x{s.offset:x}", "tamanho": s.tamanho, "fim": s.marca_fim,
             "blocos": {c.tag: c.tamanho for c in s.chunks}}
            for s in rsav.secoes
        ],
        "entropia_corpo": round(entropia(tp[INICIO_CORPO:]), 3),
        "entropia_max_psin": round(max(entropia(tp[c.offset:c.offset + c.tamanho]) for c in psins), 3),
        "strings_ascii_6+": len(re.findall(rb"[ -~]{6,}", tp[INICIO_CORPO:])),
        "problemas": verificar_estrutura(tp),
    }


# --- dump (só em dumps/) -------------------------------------------------------

def gravar_dump(tp: bytes, nome: str, pasta: Path = PASTA_DUMPS) -> Path:
    """Grava o texto plano em `pasta`. Recusa a pasta de saves, Profiles e a do jogo."""
    saves, proibidas = protecoes_locais()
    pasta_r = validar_destino(pasta, saves, proibidas)
    pasta_r.mkdir(parents=True, exist_ok=True)
    destino = validar_destino(pasta_r / f"{nome}.bin", saves, proibidas)
    with open(destino, "wb") as f:
        f.write(tp)
    return destino


# --- CLI -------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("save", type=Path, help="cópia de um save (ex.: samples/atual/...SRDR30015)")
    ap.add_argument("--chave", type=Path, default=CHAVE_PADRAO, help="arquivo da chave (padrão: keys/rdr2_pc.key)")
    ap.add_argument("--dump", type=Path, metavar="PASTA", help="grava o texto plano nesta pasta (ex.: dumps/)")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    with open(args.save, "rb") as f:  # regra 1: só leitura
        dados = f.read()
    try:
        chave = carregar_chave(args.chave)
    except (ChaveAusente, ChaveInvalida) as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2
    if not chave_valida(chave, dados):
        print("ERRO: a chave não cifra 16 zeros no bloco Z deste save (chave errada ou formato diferente)",
              file=sys.stderr)
        return 4
    tp = descriptografar(dados, chave)
    try:
        info = resumo(tp)
    except FormatoInesperado as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 5
    info = {"arquivo": args.save.name, "chave_validada_pelo_bloco_z": True, **info}
    if args.dump:
        destino = gravar_dump(tp, args.save.name, args.dump)
        info["dump"] = destino.relative_to(RAIZ_PROJETO).as_posix() if destino.is_relative_to(RAIZ_PROJETO) else str(destino)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0 if not info["problemas"] else 5


if __name__ == "__main__":
    raise SystemExit(main())
