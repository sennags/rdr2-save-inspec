"""Análise estrutural dos saves SRDR3* sem descriptografar (etapa 3).

Uso:
    python -m rdr2save.analise samples/ [--saida relatorios] [--par A B ...]

Gera, em relatorios/ (ignorado pelo git):
- mapa_<save>.md: campos da região 0x100, entropia por janela de 4 KB, blocos de
  16 bytes repetidos (com rótulos, nunca com os bytes) e a prova de alinhamento;
- diff_<a>_x_<b>.md: regiões que mudam entre dois saves, bloco a bloco;
- indice.md: lista das amostras, cópias idênticas e os relatórios gerados.

Os saves são abertos só em "rb". A única escrita é a dos relatórios, que passa por
validar_destino (regra 1). Veja docs/FORMATO.md para as conclusões.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import math
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

from rdr2save.copiar_amostras import RAIZ_PROJETO, carregar_config, validar_destino
from rdr2save.header import FIM_TITULO, MARCADOR, ler_cabecalho

BLOCO = 16
JANELA_ENTROPIA = 4096
OFF_TIMESTAMP = 0x104
OFF_RESERVADO = 0x108
OFF_CHECKSUM = 0x10C
INICIO_CORPO = 0x110
# deslocamentos usados na prova de alinhamento: pelo menos 4 bytes de cada bloco
# vizinho, para que uma coincidência ao acaso tenha chance desprezível (2^-32)
DESLOCAMENTOS_TESTE = range(4, 13)

# pares de comparação previstos no plano (etapa 3)
PARES_PADRAO = (("SRDR30000", "SRDR30001"), ("SRDR30003", "SRDR30004"), ("SRDR30000", "SRDR30015"))

_M32 = 0xFFFFFFFF


# --- leitura ----------------------------------------------------------------

def ler(caminho: Path) -> bytes:
    with open(caminho, "rb") as f:  # regra 1: só leitura
        return f.read()


def nome_slot(caminho: Path) -> str:
    """'2026-12-08_SRDR30000.bak' -> 'SRDR30000.bak' (tira a data da cópia)."""
    nome = caminho.name
    return nome.split("_", 1)[1] if "_" in nome and nome[:4].isdigit() else nome


def listar_amostras(pasta: Path) -> list[Path]:
    return sorted(p for p in pasta.rglob("*") if p.is_file() and "SRDR3" in p.name)


# --- região 0x100 -------------------------------------------------------------

def _joaat_atualizar(h: int, dados: bytes) -> int:
    """Jenkins one-at-a-time, somando cada byte como char com sinal."""
    for b in dados:
        h = (h + (b - 256 if b > 127 else b)) & _M32
        h = (h + (h << 10)) & _M32
        h ^= h >> 6
    return h


def _joaat_finalizar(h: int) -> int:
    h = (h + (h << 3)) & _M32
    h ^= h >> 11
    return (h + (h << 15)) & _M32


def _inverter_palavras(dados: bytes) -> bytes:
    """Inverte a ordem dos bytes de cada palavra de 32 bits."""
    return b"".join(dados[i:i + 4][::-1] for i in range(0, len(dados), 4))


def checksum_cabecalho(dados: bytes) -> int:
    """Checksum esperado em 0x10C: joaat encadeado do marcador e dos 8 bytes em 0x104.

    Cada trecho tem as palavras de 32 bits invertidas antes do hash; o estado
    finalizado do primeiro trecho é a semente do segundo.
    """
    h = _joaat_finalizar(_joaat_atualizar(0, _inverter_palavras(dados[0:4])))
    return _joaat_finalizar(_joaat_atualizar(h, _inverter_palavras(dados[OFF_TIMESTAMP:OFF_CHECKSUM])))


@dataclass
class Regiao100:
    zeros_fim_titulo: bool       # 0x100–0x103 são zero
    timestamp: int               # u32 big-endian em 0x104 (segundos Unix)
    reservado: int               # u32 big-endian em 0x108
    checksum: int                # u32 big-endian em 0x10C
    checksum_calculado: int

    @property
    def checksum_ok(self) -> bool:
        return self.checksum == self.checksum_calculado

    def data_utc(self) -> dt.datetime:
        return dt.datetime.fromtimestamp(self.timestamp, dt.UTC)


def ler_regiao_100(dados: bytes) -> Regiao100:
    if dados[:4] != MARCADOR or len(dados) < INICIO_CORPO:
        raise ValueError("arquivo curto ou sem o marcador 00 00 00 04")
    ts, res, chk = struct.unpack(">III", dados[OFF_TIMESTAMP:INICIO_CORPO])
    return Regiao100(
        zeros_fim_titulo=dados[FIM_TITULO - 4:FIM_TITULO] == b"\x00" * 4,
        timestamp=ts, reservado=res, checksum=chk,
        checksum_calculado=checksum_cabecalho(dados),
    )


def diferenca_timestamp_titulo(dados: bytes) -> float | None:
    """Segundos entre o timestamp de 0x104 (em horário local) e a data do título."""
    cab = ler_cabecalho(dados)
    if cab.data is None or "T" not in cab.data:
        return None
    local = dt.datetime.fromtimestamp(ler_regiao_100(dados).timestamp)
    return (local - dt.datetime.fromisoformat(cab.data)).total_seconds()


# --- entropia e blocos ------------------------------------------------------------

def entropia(dados: bytes) -> float:
    if not dados:
        return 0.0
    n = len(dados)
    return -sum(c / n * math.log2(c / n) for c in collections.Counter(dados).values())


def entropia_por_janela(dados: bytes, janela: int = JANELA_ENTROPIA) -> list[tuple[int, float]]:
    return [(off, entropia(dados[off:off + janela])) for off in range(0, len(dados), janela)]


def blocos(dados: bytes, inicio: int = 0) -> list[bytes]:
    return [dados[i:i + BLOCO] for i in range(inicio, len(dados) - BLOCO + 1, BLOCO)]


def blocos_repetidos(dados: bytes, inicio: int = INICIO_CORPO) -> dict[bytes, list[int]]:
    """Bloco alinhado -> offsets, só para blocos que aparecem mais de uma vez."""
    pos: dict[bytes, list[int]] = collections.defaultdict(list)
    for i in range(inicio - inicio % BLOCO, len(dados) - BLOCO + 1, BLOCO):
        pos[dados[i:i + BLOCO]].append(i)
    return {b: o for b, o in pos.items() if len(o) > 1}


def repeticoes_desalinhadas(dados: bytes, inicio: int = INICIO_CORPO,
                            deslocamentos=DESLOCAMENTOS_TESTE) -> int:
    """Conta janelas de 16 bytes em offsets não múltiplos de 16 que se repetem
    sem que o par de blocos alinhados que as contém também se repita.

    Numa cifra de bloco determinística alinhada a 16 bytes, uma janela desalinhada
    só se repete quando o par de blocos alinhados se repete (ex.: sequências do
    mesmo bloco). Qualquer valor > 0 indica estrutura fora do alinhamento.
    """
    total = 0
    primeiro = inicio - inicio % BLOCO
    for k in deslocamentos:
        pares: dict[bytes, set[bytes]] = collections.defaultdict(set)
        for i in range(primeiro, len(dados) - 2 * BLOCO + 1, BLOCO):
            pares[dados[i + k:i + k + BLOCO]].add(dados[i:i + 2 * BLOCO])
        total += sum(1 for s in pares.values() if len(s) > 1)
    return total


def rotular_blocos(conjunto: list[bytes], inicio: int = INICIO_CORPO) -> dict[bytes, str]:
    """Rótulos R1, R2… para os blocos repetidos, pela contagem somada no conjunto.

    R1 é o bloco mais frequente (chamado de bloco Z no FORMATO.md). Os rótulos
    substituem os bytes nos relatórios.
    """
    total: collections.Counter[bytes] = collections.Counter()
    for dados in conjunto:
        for b, offs in blocos_repetidos(dados, inicio).items():
            total[b] += len(offs)
    return {b: f"R{i}" for i, (b, _) in enumerate(total.most_common(), start=1)}


# --- comparação --------------------------------------------------------------------

def juntar_regioes(indices: list[int], folga: int = 0) -> list[tuple[int, int]]:
    """Índices de blocos -> regiões [inicio, fim) em bytes, juntando buracos <= folga blocos."""
    regioes: list[list[int]] = []
    for i in indices:
        if regioes and i - regioes[-1][1] <= folga:
            regioes[-1][1] = i + 1
        else:
            regioes.append([i, i + 1])
    return [(a * BLOCO, b * BLOCO) for a, b in regioes]


@dataclass
class Trecho:
    """Trecho de A que reaparece em B deslocado de `deslocamento` bytes."""
    inicio_a: int
    fim_a: int
    deslocamento: int
    ancoras: int


@dataclass
class Comparacao:
    tamanho_a: int
    tamanho_b: int
    blocos_diferentes: int | None            # mesmo índice; None se os tamanhos diferem
    regioes: list[tuple[int, int]] = field(default_factory=list)
    trechos: list[Trecho] = field(default_factory=list)
    blocos_conservados: int = 0                # blocos de A que reaparecem em B (com ou sem deslocamento)


def comparar(a: bytes, b: bytes, folga: int = 4) -> Comparacao:
    """Compara dois saves bloco a bloco.

    - Mesmo tamanho: lista as regiões em que o bloco do mesmo índice muda.
    - Sempre: alinha os dois arquivos por âncoras (blocos que aparecem uma única vez
      em A e em B) e agrupa âncoras consecutivas com o mesmo deslocamento em trechos.
    """
    ba, bb = blocos(a), blocos(b)
    cmp = Comparacao(len(a), len(b), None)
    if len(a) == len(b):
        dif = [i for i, (x, y) in enumerate(zip(ba, bb)) if x != y]
        cmp.blocos_diferentes = len(dif)
        cmp.regioes = juntar_regioes(dif, folga)

    conta_a = collections.Counter(ba)
    conta_b = collections.Counter(bb)
    idx_b = {blk: i for i, blk in enumerate(bb) if conta_b[blk] == 1}
    trechos: list[Trecho] = []
    for i, blk in enumerate(ba):
        if conta_a[blk] != 1 or blk not in idx_b:
            continue
        desl = (idx_b[blk] - i) * BLOCO
        t = trechos[-1] if trechos else None
        if t and t.deslocamento == desl:
            t.fim_a = (i + 1) * BLOCO
            t.ancoras += 1
        else:
            trechos.append(Trecho(i * BLOCO, (i + 1) * BLOCO, desl, 1))
    cmp.trechos = trechos

    # blocos conservados: dentro de cada trecho, o bloco de A é igual ao de B deslocado
    conservados = 0
    for t in trechos:
        d = t.deslocamento // BLOCO
        for i in range(t.inicio_a // BLOCO, t.fim_a // BLOCO):
            if 0 <= i + d < len(bb) and ba[i] == bb[i + d]:
                conservados += 1
    cmp.blocos_conservados = conservados
    return cmp


# --- relatórios ----------------------------------------------------------------------

def _hx(n: int) -> str:
    return f"0x{n:x}"


def relatorio_mapa(nome: str, dados: bytes, rotulos: dict[bytes, str]) -> str:
    r = ler_regiao_100(dados)
    dif_ts = diferenca_timestamp_titulo(dados)
    rep = blocos_repetidos(dados)
    ocorr = sum(len(o) for o in rep.values())
    total_blocos = (len(dados) - INICIO_CORPO) // BLOCO
    linhas = [
        f"# Mapa — {nome}",
        "",
        "Gerado por `python -m rdr2save.analise`. Arquivo local, fora do git (regra 5).",
        "",
        "## Geral",
        "",
        f"- tamanho: {len(dados)} bytes ({_hx(len(dados))}); múltiplo de 16: {len(dados) % BLOCO == 0}",
        f"- corpo: {_hx(INICIO_CORPO)} até o fim, {total_blocos} blocos de 16 bytes",
        f"- entropia do corpo: {entropia(dados[INICIO_CORPO:]):.3f} bits/byte",
        "",
        "## Região 0x100",
        "",
        "| Campo | Valor |",
        "|---|---|",
        f"| 0x100–0x103 são zero | {r.zeros_fim_titulo} |",
        f"| 0x104 (u32 BE, Unix) | dia {r.data_utc().date().isoformat()} (UTC) |",
        f"| diferença para a data do título | {dif_ts:+.0f} s |" if dif_ts is not None else "| diferença para a data do título | — |",
        f"| 0x108 (u32 BE) é zero | {r.reservado == 0} |",
        f"| 0x10C confere com o checksum calculado | {r.checksum_ok} |",
        "",
        "## Blocos repetidos (corpo)",
        "",
        f"- tipos de bloco repetidos: {len(rep)}; ocorrências: {ocorr} de {total_blocos} blocos ({ocorr / max(total_blocos, 1):.1%})",
        f"- todos alinhados a 16: {all(o % BLOCO == 0 for offs in rep.values() for o in offs)}",
        f"- janelas desalinhadas repetidas sem par alinhado igual (deslocamentos 4–12): {repeticoes_desalinhadas(dados)}",
        "",
        "| Rótulo | Ocorrências | Primeiro | Último | Maior sequência |",
        "|---|---|---|---|---|",
    ]
    for blk, offs in sorted(rep.items(), key=lambda kv: -len(kv[1]))[:15]:
        seq = maior = 1
        for x, y in zip(offs, offs[1:]):
            seq = seq + 1 if y - x == BLOCO else 1
            maior = max(maior, seq)
        linhas.append(f"| {rotulos.get(blk, '?')} | {len(offs)} | {_hx(offs[0])} | {_hx(offs[-1])} | {maior} |")

    linhas += [
        "",
        "## Mapa por 64 KB",
        "",
        "| Offset | Entropia | % blocos repetidos | % R1 |",
        "|---|---|---|---|",
    ]
    r1 = next((b for b, n in rotulos.items() if n == "R1"), None)
    repetidos = {o for offs in rep.values() for o in offs}
    for off in range(0, len(dados), 0x10000):
        fim = min(off + 0x10000, len(dados))
        ids = range(max(off, INICIO_CORPO), fim, BLOCO)
        n = max(len(ids), 1)
        p_rep = sum(1 for o in ids if o in repetidos) / n
        p_r1 = sum(1 for o in ids if dados[o:o + BLOCO] == r1) / n
        linhas.append(f"| {_hx(off)} | {entropia(dados[off:fim]):.3f} | {p_rep:.1%} | {p_r1:.1%} |")

    linhas += ["", "## Entropia por janela de 4 KB", "", "| Offset | Entropia |", "|---|---|"]
    linhas += [f"| {_hx(o)} | {h:.3f} |" for o, h in entropia_por_janela(dados)]
    return "\n".join(linhas) + "\n"


def relatorio_diff(nome_a: str, a: bytes, nome_b: str, b: bytes) -> str:
    cmp = comparar(a, b)
    ra, rb = ler_regiao_100(a), ler_regiao_100(b)
    linhas = [
        f"# Diferenças — {nome_a} × {nome_b}",
        "",
        "Gerado por `python -m rdr2save.analise`. Arquivo local, fora do git (regra 5).",
        "",
        f"- tamanhos: {cmp.tamanho_a} × {cmp.tamanho_b} (diferença {cmp.tamanho_b - cmp.tamanho_a:+d} bytes, "
        f"{(cmp.tamanho_b - cmp.tamanho_a) // BLOCO:+d} blocos)",
        f"- título igual: {a[4:FIM_TITULO] == b[4:FIM_TITULO]}",
        f"- timestamp 0x104: {rb.timestamp - ra.timestamp:+d} s",
        f"- checksum 0x10C igual: {ra.checksum == rb.checksum}",
        f"- primeiro bloco do corpo ({_hx(INICIO_CORPO)}) igual: {a[INICIO_CORPO:INICIO_CORPO + BLOCO] == b[INICIO_CORPO:INICIO_CORPO + BLOCO]}",
    ]
    if cmp.blocos_diferentes is not None:
        corpo = [(x, y) for x, y in cmp.regioes if y > INICIO_CORPO]
        linhas += [
            f"- blocos diferentes no mesmo offset: {cmp.blocos_diferentes} de {cmp.tamanho_a // BLOCO} "
            f"({cmp.blocos_diferentes / (cmp.tamanho_a // BLOCO):.1%})",
            f"- primeiro bloco do corpo que muda: {_hx(max(corpo[0][0], INICIO_CORPO)) if corpo else '—'}",
            "",
            f"## Regiões alteradas ({len(cmp.regioes)}, buracos de até 4 blocos unidos)",
            "",
            "| Início | Fim | Blocos |",
            "|---|---|---|",
        ]
        linhas += [f"| {_hx(x)} | {_hx(y)} | {(y - x) // BLOCO} |" for x, y in cmp.regioes]
    longos = [t for t in cmp.trechos if t.ancoras >= 8]
    linhas += [
        "",
        f"## Alinhamento por âncoras (blocos únicos em A e em B)",
        "",
        f"- blocos de A que reaparecem em B: {cmp.blocos_conservados} de {cmp.tamanho_a // BLOCO} "
        f"({cmp.blocos_conservados / (cmp.tamanho_a // BLOCO):.1%})",
        f"- trechos com 8 ou mais âncoras: {len(longos)}; deslocamentos distintos (em blocos): "
        f"{sorted({t.deslocamento // BLOCO for t in longos})}",
        "",
        "| Início em A | Fim em A | Deslocamento (bytes) | Âncoras |",
        "|---|---|---|---|",
    ]
    linhas += [f"| {_hx(t.inicio_a)} | {_hx(t.fim_a)} | {t.deslocamento:+d} | {t.ancoras} |" for t in longos]
    return "\n".join(linhas) + "\n"


# --- escrita (só em relatorios/) -----------------------------------------------------

def gravar_relatorio(caminho: Path, texto: str) -> Path:
    """Grava um relatório. Recusa destinos na pasta de saves ou em Profiles (regra 1)."""
    cfg_local = RAIZ_PROJETO / "config.local.toml"
    # sem config.local.toml não há pasta de saves conhecida; validar_destino ainda
    # recusa qualquer destino dentro de uma pasta Profiles
    saves = carregar_config(cfg_local).saves if cfg_local.exists() else caminho.parent / "__sem_pasta_de_saves__"
    pasta = validar_destino(caminho.parent, saves)
    pasta.mkdir(parents=True, exist_ok=True)
    destino = validar_destino(caminho, saves)
    with open(destino, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    return destino


# --- CLI ---------------------------------------------------------------------------------

def _achar_slot(amostras: list[Path], slot: str) -> Path | None:
    for p in amostras:
        if nome_slot(p) == slot:
            return p
    return None


def analisar_pasta(pasta: Path, saida: Path, pares=PARES_PADRAO) -> list[Path]:
    amostras = listar_amostras(pasta)
    if not amostras:
        raise SystemExit(f"nenhuma amostra SRDR3* em {pasta}")
    dados = {p: ler(p) for p in amostras}
    sha = {p: hashlib.sha1(d).hexdigest() for p, d in dados.items()}
    distintas: dict[str, Path] = {}
    for p in amostras:  # .bak vem depois do principal na ordenação
        distintas.setdefault(sha[p], p)
    unicas = list(distintas.values())
    rotulos = rotular_blocos([dados[p] for p in unicas])

    gerados = []
    for p in unicas:
        gerados.append(gravar_relatorio(saida / f"mapa_{p.name}.md", relatorio_mapa(p.name, dados[p], rotulos)))
    for slot_a, slot_b in pares:
        pa, pb = _achar_slot(amostras, slot_a), _achar_slot(amostras, slot_b)
        if pa is None or pb is None:
            print(f"par ignorado (amostra ausente): {slot_a} × {slot_b}")
            continue
        gerados.append(gravar_relatorio(saida / f"diff_{slot_a}_x_{slot_b}.md",
                                        relatorio_diff(pa.name, dados[pa], pb.name, dados[pb])))

    # quantos dos blocos repetidos aparecem repetidos em todas as amostras distintas
    em_todas = set.intersection(*(set(blocos_repetidos(dados[p])) for p in unicas))
    indice = [
        "# Índice da análise", "",
        f"Amostras: {len(amostras)}; conteúdos distintos: {len(unicas)}.", "",
        "| Amostra | Idêntica a | Tamanho | Checksum 0x10C ok |", "|---|---|---|---|",
    ]
    for p in amostras:
        igual = distintas[sha[p]]
        indice.append(f"| {p.relative_to(pasta).as_posix()} | {'—' if igual == p else igual.name} | "
                      f"{len(dados[p])} | {ler_regiao_100(dados[p]).checksum_ok} |")
    indice += ["", f"Blocos repetidos presentes (repetidos) em todas as {len(unicas)} amostras distintas: {len(em_todas)}.",
               "", "Relatórios:", ""] + [f"- {g.name}" for g in gerados]
    gerados.append(gravar_relatorio(saida / "indice.md", "\n".join(indice) + "\n"))
    return gerados


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta", type=Path, help="pasta com as cópias (ex.: samples/)")
    ap.add_argument("--saida", type=Path, default=RAIZ_PROJETO / "relatorios")
    ap.add_argument("--par", nargs=2, action="append", metavar=("A", "B"),
                    help="par extra de slots a comparar (ex.: SRDR30000 SRDR30015)")
    args = ap.parse_args(argv)
    pares = list(PARES_PADRAO) + [tuple(p) for p in (args.par or [])]
    sys.stdout.reconfigure(encoding="utf-8")
    for g in analisar_pasta(args.pasta, args.saida, pares):
        print(g.relative_to(RAIZ_PROJETO) if g.is_relative_to(RAIZ_PROJETO) else g)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
