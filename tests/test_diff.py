"""Etapa 5: comparação de pares de saves (modo descriptografado e modo cifrado).

Os pares sintéticos imitam o protocolo: um par com a ação (contador +1 e flag que liga),
uma repetição da mesma ação, e um controle sem ação em que só o "ruído" muda (um float,
como posição ou relógio). O sinal precisa sobrar só com o que a ação mudou.
"""

from __future__ import annotations

import io
import os
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

import pso_sintetico as ps
from rdr2save import crypto, diff
from rdr2save.copiar_amostras import RAIZ_PROJETO, DestinoProibido

SAMPLES = RAIZ_PROJETO / "samples"
CONTADOR = f"CODE:{ps.RAIZ:08x}.{ps.CONTADOR:08x}"
FLAG = f"CODE:{ps.RAIZ:08x}.{ps.FLAG:08x}"
RUIDO = f"CODE:{ps.RAIZ:08x}.{ps.RUIDO:08x}"


def _cifrar(tp: bytes, chave: bytes) -> bytes:
    enc = Cipher(algorithms.AES(chave), modes.ECB()).encryptor()
    return tp[:crypto.INICIO_CORPO] + enc.update(tp[crypto.INICIO_CORPO:])


def _lido(**code):
    return diff.ler_secoes(ps.save(code=code))


def _chaves_sinal(sinal) -> set[str]:
    return {m.chave for m in sinal}


# --- comparação de campos ----------------------------------------------------------------------

def test_mudancas_com_tipo_valores_delta_e_dica():
    d = diff.comparar_secoes(_lido(contador=3, flag=0, ruido=0.5), _lido(contador=4, flag=1, ruido=0.75))
    m = {x.chave: x for x in d["CODE"].mudancas}
    assert set(m) == {CONTADOR, FLAG, RUIDO}
    assert (m[CONTADOR].antes, m[CONTADOR].depois, m[CONTADOR].delta) == (3, 4, 1)
    assert "contador +1" in m[CONTADOR].dica
    assert m[FLAG].tipo == "bool" and "liga" in m[FLAG].dica
    assert m[RUIDO].delta == 0.25
    assert d["S000"].mudancas == []


def test_bits_de_flags_aparecem_na_dica():
    d = diff.comparar_secoes(_lido(contador=0b0101), _lido(contador=0b1101))
    (m,) = d["CODE"].mudancas
    assert "liga bit 3" in m.dica


def test_array_que_cresce_mostra_elemento_novo():
    d = diff.comparar_secoes(_lido(lista=(1, 2)), _lido(lista=(1, 2, 3)))
    novos = [m for m in d["CODE"].mudancas if m.dica == "novo"]
    assert [m.chave for m in novos] == [f"CODE:{ps.RAIZ:08x}.{ps.LISTA:08x}[2]"] and novos[0].depois == 3


def test_bytes_fora_de_campo_sao_detectados_mas_ficam_fora_do_sinal():
    a, b = _lido(lixo=0x1111), _lido(lixo=0x2222)
    d = diff.comparar_secoes(a, b)
    soltos = [m for m in d["CODE"].mudancas if m.tipo == "bytes"]
    assert len(soltos) == 1 and soltos[0].chave.startswith(f"CODE:bloco1({ps.RAIZ:08x})[0]+0x")
    assert diff.cruzar(d, [], [])[0] == []
    assert len(diff.cruzar(d, [], [], soltos=True)[0]) == 1


def test_cruzar_exige_repeticoes_e_desconta_controle():
    principal = diff.comparar_secoes(_lido(contador=3, flag=0, ruido=0.5), _lido(contador=4, flag=1, ruido=0.6))
    repeticao = diff.comparar_secoes(_lido(contador=4, flag=1, ruido=0.6), _lido(contador=5, flag=1, ruido=0.9))
    controle = diff.comparar_secoes(_lido(contador=5, ruido=0.9), _lido(contador=5, ruido=0.1))

    sinal, comuns, descartadas = diff.cruzar(principal, [], [controle])
    assert _chaves_sinal(sinal) == {CONTADOR, FLAG} and descartadas == 1

    sinal, comuns, descartadas = diff.cruzar(principal, [repeticao], [controle])
    assert _chaves_sinal(sinal) == {CONTADOR}
    assert comuns == 2 and descartadas == 1     # contador e ruído nas duas; o ruído sai pelo controle


# --- arquivos cifrados, modo cifrado e CLI -------------------------------------------------------

@pytest.fixture
def pares_cifrados(tmp_path):
    chave = os.urandom(32)
    estados = {
        "a": dict(contador=3, flag=0, ruido=0.5), "b": dict(contador=4, flag=1, ruido=0.6),
        "c": dict(contador=4, flag=1, ruido=0.6), "d": dict(contador=5, flag=1, ruido=0.9),
        "e": dict(contador=5, flag=1, ruido=0.9), "f": dict(contador=5, flag=1, ruido=0.2),
    }
    caminhos = {}
    for nome, code in estados.items():
        p = tmp_path / "samples" / f"2026-01-0{len(caminhos) + 1}_SRDR3000{len(caminhos)}"
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(_cifrar(ps.save(code=code), chave))
        caminhos[nome] = p
    return chave, caminhos


def test_analisar_arquivos_cifrados(pares_cifrados):
    chave, c = pares_cifrados
    r = diff.analisar([(c["a"], c["b"]), (c["c"], c["d"])], [(c["e"], c["f"])], chave=chave)
    assert r.modo == "descriptografado"
    assert _chaves_sinal(r.sinal) == {CONTADOR}
    assert r.repeticoes == 1 and r.descartadas_pelo_controle == 1


def test_chave_errada_e_recusada(pares_cifrados):
    _, c = pares_cifrados
    with pytest.raises(crypto.FormatoInesperado):
        diff.analisar([(c["a"], c["b"])], [], chave=os.urandom(32))


def test_modo_cifrado_lista_blocos(pares_cifrados):
    _, c = pares_cifrados
    r = diff.analisar([(c["a"], c["b"])], [(c["e"], c["f"])], cifrado=True)
    assert r.modo == "cifrado"
    principal = {m.chave for m in r.principal["cifrado"].mudancas}
    assert principal and all(k.startswith("bloco@0x") for k in principal)
    # o bloco do float de ruído muda nos dois pares e sai pelo controle
    assert r.descartadas_pelo_controle >= 1 and len(r.sinal) < len(principal)


def test_modo_cifrado_com_tamanhos_diferentes():
    d = diff.comparar_cifrado(bytes(64), bytes(80))
    (m,) = d["cifrado"].mudancas
    assert m.tipo == "tamanho" and not d["cifrado"].psin_mesmo_tamanho


def test_cli_grava_so_na_pasta_de_relatorios(pares_cifrados, tmp_path):
    _, c = pares_cifrados
    saida = tmp_path / "relatorios"
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = diff.main([str(c["a"]), str(c["b"]), "--cifrado", "--saida", str(saida),
                        "--controle", str(c["e"]), str(c["f"])])
    assert rc == 0
    texto = buf.getvalue()
    assert "modo: cifrado" in texto and "SINAL:" in texto
    gerados = sorted(p.name for p in saida.iterdir())
    assert gerados == [f"diff5_{c['a'].name}_x_{c['b'].name}.json", f"diff5_{c['a'].name}_x_{c['b'].name}.md"]


def test_cli_recusa_relatorio_em_profiles(pares_cifrados, tmp_path):
    _, c = pares_cifrados
    with pytest.raises(DestinoProibido), redirect_stdout(io.StringIO()):
        diff.main([str(c["a"]), str(c["b"]), "--cifrado", "--saida", str(tmp_path / "Profiles" / "x")])
    assert not (tmp_path / "Profiles").exists()


def test_diff_so_abre_saves_em_rb(pares_cifrados, monkeypatch):
    chave, c = pares_cifrados
    modos = []
    abrir = open

    def espiao(arquivo, modo="r", *a, **k):
        if Path(arquivo).parent == c["a"].parent:
            modos.append(modo)
        return abrir(arquivo, modo, *a, **k)

    monkeypatch.setattr("builtins.open", espiao)
    diff.analisar([(c["a"], c["b"])], [(c["e"], c["f"])], chave=chave)
    diff.analisar([(c["a"], c["b"])], [], cifrado=True)
    assert modos and set(modos) == {"rb"}


# --- amostras reais ------------------------------------------------------------------------------

def _amostra(slot: str) -> Path:
    achados = [p for p in sorted(SAMPLES.glob(f"*/*_{slot}")) if p.suffix != ".bak"]
    if not achados:
        pytest.skip(f"amostra {slot} ausente")
    return achados[0]


@pytest.fixture(scope="module")
def chave_real():
    if not crypto.CHAVE_PADRAO.is_file():
        pytest.skip("sem chave em keys/")
    return crypto.carregar_chave()


@pytest.mark.parametrize("a, b", [("SRDR30000", "SRDR30001"), ("SRDR30003", "SRDR30004")])
def test_amostras_saves_seguidos_so_mudam_a_code(chave_real, a, b):
    r = diff.analisar([(_amostra(a), _amostra(b))], [], chave=chave_real)
    por_secao = {n: len(d.mudancas) for n, d in r.principal.items()}
    assert por_secao["CODE"] > 0
    assert all(v == 0 for n, v in por_secao.items() if n != "CODE"), "uma seção S mudou entre saves seguidos"


def test_amostras_progresso_muda_secoes_s(chave_real):
    """30000 → 30015 tem progresso real (38,6% → 39,1%): as seções S também mudam."""
    r = diff.analisar([(_amostra("SRDR30000"), _amostra("SRDR30015"))], [], chave=chave_real)
    assert sum(len(d.mudancas) for n, d in r.principal.items() if n != "CODE") > 0


def test_amostras_modo_cifrado_bate_com_a_etapa_3(chave_real):
    """1.974 blocos diferentes entre 30000 e 30001, como no relatório da etapa 3."""
    r = diff.analisar([(_amostra("SRDR30000"), _amostra("SRDR30001"))], [], cifrado=True)
    assert len(r.principal["cifrado"].mudancas) == 1974


def test_familia_casa_registros_diferentes_da_mesma_lista():
    """Cada repetição liga um elemento diferente da lista (como 2 animais do compêndio)."""
    principal = diff.comparar_secoes(_lido(lista=(0, 0, 0)), _lido(lista=(0, 1, 0)))
    repeticao = diff.comparar_secoes(_lido(lista=(0, 1, 0)), _lido(lista=(0, 1, 1)))
    assert diff.cruzar(principal, [repeticao], [])[0] == []
    sinal, _, _ = diff.cruzar(principal, [repeticao], [], por_familia=True)
    assert _chaves_sinal(sinal) == {f"CODE:{ps.RAIZ:08x}.{ps.LISTA:08x}[1]"}
    assert diff.familia("S000:a.b[3].c[12].d") == "S000:a.b[].c[].d"
