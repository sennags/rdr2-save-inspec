"""Etapa 3: análise estrutural sem descriptografar.

Casos sintéticos sempre rodam. Os testes com amostras reais são pulados se
samples/ estiver vazia. Nenhum byte de save aparece nos asserts nem nos relatórios.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import subprocess
import sys

import pytest

from rdr2save import analise as an
from rdr2save.copiar_amostras import RAIZ_PROJETO, DestinoProibido
from rdr2save.header import MARCADOR, ler_cabecalho

SAMPLES = RAIZ_PROJETO / "samples"


def _amostras():
    lista = an.listar_amostras(SAMPLES) if SAMPLES.exists() else []
    if not lista:
        pytest.skip("sem amostras em samples/")
    return lista


def _distintas():
    vistos, saida = set(), []
    for p in _amostras():
        d = an.ler(p)
        h = hashlib.sha1(d).hexdigest()
        if h not in vistos:
            vistos.add(h)
            saida.append((p, d))
    return saida


def _slot(slot):
    p = an._achar_slot(_amostras(), slot)
    if p is None:
        pytest.skip(f"amostra ausente: {slot}")
    return an.ler(p)


# --- sintéticos ---------------------------------------------------------------

def test_joaat_valores_conhecidos():
    # valores de referência públicos do Jenkins one-at-a-time
    assert an._joaat_finalizar(an._joaat_atualizar(0, b"a")) == 0xCA2E9442
    frase = b"The quick brown fox jumps over the lazy dog"
    assert an._joaat_finalizar(an._joaat_atualizar(0, frase)) == 0x519E91F5


def _cabecalho_sintetico(ts: int, titulo: str = "Missão (1.0%) - 01/02/26 03:04:05") -> bytearray:
    d = bytearray(MARCADOR + titulo.encode("utf-16-le").ljust(0x100, b"\x00"))
    d += ts.to_bytes(4, "big") + bytes(4)
    d += an.checksum_cabecalho(bytes(d) + bytes(4)).to_bytes(4, "big")
    return d + os.urandom(64)


def test_checksum_depende_so_do_marcador_e_do_timestamp():
    a = _cabecalho_sintetico(1_800_000_000)
    b = _cabecalho_sintetico(1_800_000_000, "Outro título (2.0%) - 01/02/26 03:04:05")
    c = _cabecalho_sintetico(1_800_000_001)
    assert an.ler_regiao_100(bytes(a)).checksum_ok
    assert a[0x10C:0x110] == b[0x10C:0x110]      # o título não entra no checksum
    assert a[0x10C:0x110] != c[0x10C:0x110]      # o timestamp entra
    a[0x105] ^= 1
    assert not an.ler_regiao_100(bytes(a)).checksum_ok


def test_regiao_100_campos():
    r = an.ler_regiao_100(bytes(_cabecalho_sintetico(1_800_000_000)))
    assert r.zeros_fim_titulo and r.reservado == 0
    assert r.data_utc() == dt.datetime.fromtimestamp(1_800_000_000, dt.UTC)


def _ecb_falso(n_blocos: int, seed: int = 1) -> bytes:
    """Imita um corpo cifrado em ECB: blocos aleatórios, com repetições e sequências alinhadas."""
    import random
    rnd = random.Random(seed)
    comuns = [rnd.randbytes(16) for _ in range(3)]
    saida = []
    while len(saida) < n_blocos:
        r = rnd.random()
        if r < 0.2:
            saida += [comuns[0]] * rnd.randint(1, 20)
        elif r < 0.3:
            saida.append(rnd.choice(comuns))
        else:
            saida.append(rnd.randbytes(16))
    return bytes(0x110) + b"".join(saida[:n_blocos])


def test_ecb_falso_nao_tem_repeticao_desalinhada():
    d = _ecb_falso(4000)
    rep = an.blocos_repetidos(d)
    assert rep and all(o % 16 == 0 for offs in rep.values() for o in offs)
    assert an.repeticoes_desalinhadas(d) == 0


def test_texto_com_repeticao_desalinhada_e_detectado():
    import random
    rnd = random.Random(2)
    padrao = rnd.randbytes(24)
    corpo = bytearray(rnd.randbytes(16 * 400))
    for off in (37, 1001, 2051, 4099):  # mesmo trecho em offsets não alinhados
        corpo[off:off + 24] = padrao
    assert an.repeticoes_desalinhadas(bytes(0x110) + bytes(corpo)) > 0


def test_comparar_mesmo_tamanho():
    a = _ecb_falso(500)
    b = bytearray(a)
    b[0x110 + 16 * 100] ^= 0xFF
    b[0x110 + 16 * 102] ^= 0xFF
    cmp = an.comparar(a, bytes(b))
    assert cmp.blocos_diferentes == 2
    assert cmp.regioes == [(0x110 + 16 * 100, 0x110 + 16 * 103)]


def test_comparar_com_insercao_de_blocos():
    a = _ecb_falso(600, seed=3)
    corte = 0x110 + 16 * 250
    b = a[:corte] + os.urandom(32) + a[corte:]
    cmp = an.comparar(a, b)
    assert cmp.blocos_diferentes is None
    assert {t.deslocamento for t in cmp.trechos if t.ancoras >= 8} == {0, 32}
    assert cmp.blocos_conservados >= 0.8 * len(a) // 16  # fora dos trechos (zeros do início) não conta


def test_juntar_regioes():
    assert an.juntar_regioes([1, 2, 5, 20], folga=3) == [(16, 96), (320, 336)]


def test_gravar_relatorio_recusa_profiles(tmp_path):
    with pytest.raises(DestinoProibido):
        an.gravar_relatorio(tmp_path / "Profiles" / "x.md", "x")
    assert not (tmp_path / "Profiles").exists()


# --- amostras reais --------------------------------------------------------------

def test_amostras_regiao_100():
    for p in _amostras():
        d = an.ler(p)
        r = an.ler_regiao_100(d)
        assert len(d) % 16 == 0, p.name
        assert r.zeros_fim_titulo and r.reservado == 0, p.name
        assert r.checksum_ok, p.name
        dif = an.diferenca_timestamp_titulo(d)
        assert dif is not None and -120 <= dif <= 0, p.name  # 0x104 é Unix, até 2 min antes do título


def test_amostras_blocos_repetidos_alinhados():
    """Critério da etapa 3: todo bloco repetido está alinhado a 16 bytes."""
    for p, d in _distintas():
        rep = an.blocos_repetidos(d, inicio=0)
        assert rep, p.name
        assert all(o % 16 == 0 for offs in rep.values() for o in offs), p.name
        assert an.repeticoes_desalinhadas(d) == 0, p.name


def test_amostras_compartilham_blocos_repetidos():
    """Os mesmos blocos cifrados se repetem em saves de jogadas diferentes: mesma chave, sem IV por arquivo."""
    conjuntos = [set(an.blocos_repetidos(d)) for _, d in _distintas()]
    if len(conjuntos) < 2:
        pytest.skip("menos de 2 amostras distintas")
    assert len(set.intersection(*conjuntos)) >= 100


def test_par_30000_30001():
    a, b = _slot("SRDR30000"), _slot("SRDR30001")
    ra, rb = an.ler_regiao_100(a), an.ler_regiao_100(b)
    ta = dt.datetime.fromisoformat(ler_cabecalho(a).data)
    tb = dt.datetime.fromisoformat(ler_cabecalho(b).data)
    assert rb.timestamp - ra.timestamp == (tb - ta).total_seconds()
    cmp = an.comparar(a, b)
    corpo = [r for r in cmp.regioes if r[1] > an.INICIO_CORPO]
    assert 0 < cmp.blocos_diferentes < 0.1 * len(a) // 16
    assert corpo[0][0] >= 0x10000  # os primeiros ~64 KB do corpo não mudam
    primeiro_bloco_igual = a[0x110:0x120] == b[0x110:0x120]
    assert primeiro_bloco_igual


def test_par_30000_30015_conserva_blocos_deslocados():
    a, b = _slot("SRDR30000"), _slot("SRDR30015")
    cmp = an.comparar(a, b)
    assert len(a) != len(b)
    assert cmp.blocos_conservados > 0.5 * len(a) // 16


def test_cli_gera_relatorios_sem_bytes(tmp_path):
    amostras = _amostras()
    subprocess.run([sys.executable, "-m", "rdr2save.analise", str(SAMPLES), "--saida", str(tmp_path)],
                   check=True, capture_output=True, cwd=RAIZ_PROJETO)
    mapas = sorted(tmp_path.glob("mapa_*.md"))
    assert mapas and (tmp_path / "indice.md").exists()
    assert {m.name for m in mapas} <= {f"mapa_{p.name}.md" for p in amostras}
    # nenhum relatório traz bytes dos blocos repetidos mais comuns
    d = an.ler(amostras[0])
    comuns = sorted(an.blocos_repetidos(d).items(), key=lambda kv: -len(kv[1]))[:5]
    for rel in tmp_path.glob("*.md"):
        texto = rel.read_text(encoding="utf-8").lower()
        vazou = any(blk.hex() in texto or blk.hex(" ") in texto for blk, _ in comuns)
        assert not vazou, rel.name


def test_amostras_corpo_sem_tags_e_sem_cauda_vazia():
    """O corpo não tem tags ASCII conhecidas e não termina em área vazia (nem no autosave)."""
    for p, d in _distintas():
        corpo = d[an.INICIO_CORPO:]
        for tag in (b"RSAV", b"CHKS", b"PSIN"):
            tem_tag = tag in corpo
            assert not tem_tag, (p.name, tag)
        sem_zeros_no_fim = d[-16:] != bytes(16)
        sem_sequencia_no_fim = d[-16:] != d[-32:-16]
        assert sem_zeros_no_fim and sem_sequencia_no_fim, p.name
