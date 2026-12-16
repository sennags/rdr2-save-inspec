"""Parser do cabeçalho em texto plano dos saves SRDR3* (etapa 2).

Uso:
    python -m rdr2save.header <arquivo_de_save>

Formato (veja docs/FORMATO.md, seção "Cabeçalho"):
- 0x00–0x03: marcador 00 00 00 04;
- 0x04: título em UTF-16LE terminado em 00 00, dentro da região até 0x104.

O título segue o padrão
    [(Salvamento Automático) ]<missão> (<NN.N>%) - MM/DD/AA HH:MM:SS
Um título fora do padrão não gera erro: os campos ficam None e o título bruto é mantido.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

MARCADOR = b"\x00\x00\x00\x04"
INICIO_TITULO = 0x04
FIM_TITULO = 0x104
PREFIXO_AUTOSAVE = "(Salvamento Automático)"

_RE_TITULO = re.compile(
    r"^(?P<autosave>\(Salvamento Automático\)\s+)?"
    r"(?P<missao>.+?)\s+"
    r"\((?P<percentual>\d{1,3}(?:\.\d+)?)%\)\s+-\s+"
    r"(?P<mes>\d{2})/(?P<dia>\d{2})/(?P<ano>\d{2})"
    r"(?:\s+(?P<hora>\d{2}):(?P<min>\d{2}):(?P<seg>\d{2}))?$"
)


class CabecalhoInvalido(ValueError):
    """O arquivo não começa com o marcador esperado."""


@dataclass
class Cabecalho:
    titulo: str
    autosave: bool | None
    missao: str | None
    percentual: float | None
    data: str | None  # ISO 8601, horário local do save, sem fuso


def ler_titulo(dados: bytes) -> str:
    if dados[:4] != MARCADOR:
        raise CabecalhoInvalido("marcador 00 00 00 04 ausente em 0x00")
    regiao = dados[INICIO_TITULO:FIM_TITULO]
    fim = len(regiao)
    for i in range(0, len(regiao) - 1, 2):
        if regiao[i:i + 2] == b"\x00\x00":
            fim = i
            break
    return regiao[:fim].decode("utf-16-le", errors="replace")


def interpretar_titulo(titulo: str) -> Cabecalho:
    m = _RE_TITULO.match(titulo.strip())
    if not m:
        return Cabecalho(titulo=titulo, autosave=None, missao=None, percentual=None, data=None)
    try:
        data = dt.datetime(
            2000 + int(m["ano"]), int(m["mes"]), int(m["dia"]),
            int(m["hora"] or 0), int(m["min"] or 0), int(m["seg"] or 0),
        )
        data_iso = data.isoformat() if m["hora"] else data.date().isoformat()
    except ValueError:
        data_iso = None
    return Cabecalho(
        titulo=titulo,
        autosave=m["autosave"] is not None,
        missao=m["missao"],
        percentual=float(m["percentual"]),
        data=data_iso,
    )


def ler_cabecalho(dados: bytes) -> Cabecalho:
    return interpretar_titulo(ler_titulo(dados))


def ler_arquivo(caminho: Path) -> Cabecalho:
    with open(caminho, "rb") as f:  # regra 1: só leitura
        return ler_cabecalho(f.read(FIM_TITULO))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("arquivo", type=Path)
    ap.add_argument("--titulo", action="store_true", help="inclui o título bruto na saída")
    args = ap.parse_args(argv)
    cab = asdict(ler_arquivo(args.arquivo))
    if not args.titulo:
        cab.pop("titulo")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(cab, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
