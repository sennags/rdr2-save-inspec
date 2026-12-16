"""Etapa 2: parser do cabeçalho.

Os testes com amostras reais leem os títulos completos de samples/esperado.json
(ignorado pelo git) e são pulados se as amostras não existirem.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from rdr2save.copiar_amostras import RAIZ_PROJETO
from rdr2save.header import (
    MARCADOR,
    CabecalhoInvalido,
    interpretar_titulo,
    ler_arquivo,
    ler_cabecalho,
)

SAMPLES = RAIZ_PROJETO / "samples"
ESPERADO = SAMPLES / "esperado.json"


def _esperado() -> dict:
    if not ESPERADO.exists():
        pytest.skip("samples/esperado.json ausente")
    return json.loads(ESPERADO.read_text(encoding="utf-8"))


def _sintetico(titulo: str) -> bytes:
    corpo = titulo.encode("utf-16-le") + b"\x00\x00"
    return MARCADOR + corpo.ljust(0x100, b"\x00") + b"\x01\x02\x03\x04" + b"\x00" * 12


# --- casos sintéticos -------------------------------------------------------

def test_sintetico_sem_autosave():
    cab = ler_cabecalho(_sintetico("Missão Teste (12.5%) - 03/04/25 13:14:15"))
    assert cab.autosave is False
    assert cab.missao == "Missão Teste"
    assert cab.percentual == 12.5
    assert cab.data == "2025-03-04T13:14:15"


def test_sintetico_com_autosave():
    cab = ler_cabecalho(_sintetico("(Salvamento Automático) Outra (Missão) (100.0%) - 12/31/26 00:00:01"))
    assert cab.autosave is True
    assert cab.missao == "Outra (Missão)"
    assert cab.percentual == 100.0
    assert cab.data == "2026-12-31T00:00:01"


def test_sintetico_fora_do_padrao():
    titulo = "Chapter 2 - Some Mission 39%"
    cab = ler_cabecalho(_sintetico(titulo))
    assert cab.titulo == titulo
    assert (cab.autosave, cab.missao, cab.percentual, cab.data) == (None, None, None, None)


def test_data_invalida_vira_none():
    cab = interpretar_titulo("Missão (1.0%) - 13/40/26 10:00:00")
    assert cab.missao == "Missão" and cab.data is None


def test_marcador_ausente():
    with pytest.raises(CabecalhoInvalido):
        ler_cabecalho(b"\x00" * 0x110)


# --- amostras reais ---------------------------------------------------------

def test_amostras_titulo_bate_com_esperado():
    esperado = _esperado()
    lidos = 0
    for rel, info in esperado.items():
        caminho = SAMPLES / rel
        if not caminho.exists():
            continue
        cab = ler_arquivo(caminho)
        assert cab.titulo == info["titulo"], rel
        assert cab.missao is not None and cab.percentual is not None and cab.data is not None, rel
        # o título remontado a partir dos campos é igual ao bruto
        d = cab.data
        remontado = (
            ("(Salvamento Automático) " if cab.autosave else "")
            + f"{cab.missao} ({cab.percentual:.1f}%) - {d[5:7]}/{d[8:10]}/{d[2:4]} {d[11:]}"
        )
        assert remontado == info["titulo"], rel
        lidos += 1
    assert lidos > 0


@pytest.mark.parametrize(
    "rel, autosave, missao, percentual, dia",
    [
        ("atual/2026-12-08_SRDR30000", False, "Arcádia para Amadores", 38.6, "2026-12-08"),
        ("atual/2026-12-08_SRDR30001", False, "Arcádia para Amadores", 38.6, "2026-12-08"),
        ("atual/2026-12-10_SRDR30015", True, "Arcádia para Amadores", 39.1, "2026-12-10"),
    ],
)
def test_amostras_jogada_atual(rel, autosave, missao, percentual, dia):
    caminho = SAMPLES / rel
    if not caminho.exists():
        pytest.skip(f"amostra ausente: {rel}")
    cab = ler_arquivo(caminho)
    assert cab.autosave is autosave
    assert cab.missao == missao
    assert cab.percentual == percentual
    assert cab.data.startswith(dia + "T")


def test_cli_30015():
    caminho = SAMPLES / "atual/2026-12-10_SRDR30015"
    if not caminho.exists():
        pytest.skip("amostra ausente")
    saida = subprocess.run(
        [sys.executable, "-m", "rdr2save.header", str(caminho)],
        capture_output=True, check=True, cwd=RAIZ_PROJETO,
    ).stdout.decode("utf-8")
    obj = json.loads(saida)
    assert list(obj) == ["autosave", "missao", "percentual", "data"]
    assert obj["autosave"] is True
    assert obj["missao"] == "Arcádia para Amadores"
    assert obj["percentual"] == 39.1
    assert obj["data"].startswith("2026-12-10T")
