"""Etapa 4: descriptografia do corpo e leitura do contêiner RSAV.

Os casos sintéticos usam uma chave aleatória e sempre rodam. Os testes com as amostras
reais são pulados sem a chave em keys/ ou sem amostras. Nenhum assert imprime bytes do
save ou da chave quando falha: as comparações viram booleanos e contagens.
"""

from __future__ import annotations

import collections
import hashlib
import io
import os
import struct
import subprocess
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from rdr2save import analise as an
from rdr2save import copiar_amostras as ca
from rdr2save import crypto
from rdr2save.copiar_amostras import RAIZ_PROJETO, DestinoProibido

SAMPLES = RAIZ_PROJETO / "samples"


# --- montagem de um save sintético --------------------------------------------

def _pso(conteudo: bytes) -> bytes:
    """Um bloco PSO mínimo: PSIN, PMAP, PSCH, PSIG e o rodapé CHKS, completado com 'p'."""
    psin = b"PSIN" + struct.pack(">I", 16 + len(conteudo)) + b"p" * 8 + conteudo
    pmap = b"PMAP" + struct.pack(">I", 0x48) + bytes(0x40)
    psch = b"PSCH" + struct.pack(">I", 0x20) + bytes(0x18)
    psig = b"PSIG" + struct.pack(">I", 0x1C) + bytes(0x14)
    dados = psin + pmap + psch + psig
    chks = b"CHKS" + struct.pack(">III", 0x14, len(dados) + 0x14, 0x12345678) + b"yppp"
    bloco = dados + chks
    return bloco + b"p" * (-len(bloco) % 16)


def _texto_plano(conteudos: list[bytes]) -> bytes:
    """Arquivo inteiro em claro: cabeçalho de 0x110 bytes + RSAV + CODE + S000...."""
    blocos = [_pso(c) for c in conteudos]
    n = len(blocos) - 1
    off = (crypto.OFF_TABELA + 16 * n + 15) // 16 * 16
    corpo, entradas, offsets = b"", [], []
    for i, b in enumerate(blocos):
        nome, fim = (b"CODE", b"ENDC") if i == 0 else (f"S{i - 1:03d}".encode(), b"ENDS")
        offsets.append(off + len(corpo))
        corpo += nome + bytes(12) + b + fim + bytes(12)
    for i in range(1, len(blocos)):
        entradas.append(struct.pack("<IIII", 0x1000 + i, 0, offsets[i], len(blocos[i])))
    rsav = b"RSAV" + struct.pack("<IIII", 3, offsets[0], len(blocos[0]), n) + b"".join(entradas)
    rsav += bytes(off - len(rsav))
    cabecalho = (b"\x00\x00\x00\x04" + "Teste (1.0%) - 01/02/26 10:00:00".encode("utf-16-le")).ljust(0x110, b"\x00")
    return cabecalho + rsav + corpo


def _cifrar(tp: bytes, chave: bytes) -> bytes:
    enc = Cipher(algorithms.AES(chave), modes.ECB()).encryptor()
    return tp[:crypto.INICIO_CORPO] + enc.update(tp[crypto.INICIO_CORPO:])


@pytest.fixture
def sintetico():
    chave = os.urandom(32)
    tp = _texto_plano([bytes(4096) + b"\xff" * 512, bytes(1024) + b"dados", b"\x01\x02" * 200])
    return chave, tp, _cifrar(tp, chave)


# --- casos sintéticos -------------------------------------------------------------

def test_ida_e_volta(sintetico):
    chave, tp, cifrado = sintetico
    assert cifrado[:crypto.INICIO_CORPO] == tp[:crypto.INICIO_CORPO]
    assert cifrado != tp
    assert crypto.descriptografar(cifrado, chave) == tp


def test_bloco_z_e_validacao_da_chave(sintetico):
    chave, _, cifrado = sintetico
    assert crypto.bloco_z(cifrado) == crypto.cifrar_zeros(chave)
    assert crypto.chave_valida(chave, cifrado)
    assert not crypto.chave_valida(os.urandom(32), cifrado)
    assert not crypto.chave_valida(chave[:16], cifrado)


def test_le_rsav_sintetico(sintetico):
    _, tp, _ = sintetico
    rsav = crypto.ler_rsav(tp)
    assert rsav.versao == 3
    assert [s.nome for s in rsav.secoes] == ["CODE", "S000", "S001"]
    assert [s.marca_fim for s in rsav.secoes] == ["ENDC", "ENDS", "ENDS"]
    assert all(tuple(c.tag for c in s.chunks) == crypto.ORDEM_PSO for s in rsav.secoes)
    assert rsav.secoes[0].hash is None and rsav.secoes[1].hash == 0x1001
    assert crypto.verificar_estrutura(tp) == []


def test_estrutura_com_defeito_e_acusada(sintetico):
    _, tp, _ = sintetico
    chks = crypto.ler_rsav(tp).secoes[1].chunk("CHKS")
    errado = bytearray(tp)
    struct.pack_into(">I", errado, chks.offset + 8, 1)  # tamanho coberto errado
    assert any("CHKS cobre" in p for p in crypto.verificar_estrutura(bytes(errado)))
    assert any("termina" in p for p in crypto.verificar_estrutura(tp + bytes(16)))


def test_chave_errada_nao_da_rsav(sintetico):
    _, _, cifrado = sintetico
    tp_errado = crypto.descriptografar(cifrado, os.urandom(32))
    with pytest.raises(crypto.FormatoInesperado):
        crypto.ler_rsav(tp_errado)
    assert crypto.verificar_estrutura(tp_errado)


def test_tamanho_fora_do_formato_e_recusado():
    with pytest.raises(crypto.FormatoInesperado):
        crypto.descriptografar(bytes(0x110 + 17), os.urandom(32))


def test_carregar_chave(tmp_path):
    with pytest.raises(crypto.ChaveAusente):
        crypto.carregar_chave(tmp_path / "nao_existe.key")
    curta = tmp_path / "curta.key"
    curta.write_bytes(os.urandom(16))
    with pytest.raises(crypto.ChaveInvalida):
        crypto.carregar_chave(curta)
    boa = tmp_path / "boa.key"
    chave = os.urandom(32)
    boa.write_bytes(chave)
    assert crypto.carregar_chave(boa) == chave


def test_dump_grava_so_em_pasta_permitida(sintetico, tmp_path, monkeypatch):
    _, tp, _ = sintetico
    destino = crypto.gravar_dump(tp, "teste", tmp_path / "dumps")
    assert destino.read_bytes() == tp and destino.suffix == ".bin"
    with pytest.raises(DestinoProibido):
        crypto.gravar_dump(tp, "teste", tmp_path / "Profiles" / "PERFIL")
    jogo = tmp_path / "Jogos" / "RDR2"
    monkeypatch.setattr(crypto, "protecoes_locais", lambda: (tmp_path / "saves", (jogo,)))
    with pytest.raises(DestinoProibido):
        crypto.gravar_dump(tp, "teste", jogo / "dumps")
    assert not jogo.exists()


def test_cli_sintetico(sintetico, tmp_path):
    chave, _, cifrado = sintetico
    save, arq_chave = tmp_path / "SRDR30000", tmp_path / "k.key"
    save.write_bytes(cifrado)
    arq_chave.write_bytes(chave)
    saida = io.StringIO()
    with redirect_stdout(saida):
        assert crypto.main([str(save), "--chave", str(arq_chave), "--dump", str(tmp_path / "d")]) == 0
    assert '"problemas": []' in saida.getvalue()
    assert chave.hex() not in saida.getvalue().lower()
    assert (tmp_path / "d" / "SRDR30000.bin").exists()
    arq_chave.write_bytes(os.urandom(32))
    assert crypto.main([str(save), "--chave", str(arq_chave)]) == 4
    assert crypto.main([str(save), "--chave", str(tmp_path / "nao_existe.key")]) == 2


# --- amostras reais (precisam da chave em keys/) -----------------------------------

def _chave():
    try:
        return crypto.carregar_chave()
    except (crypto.ChaveAusente, crypto.ChaveInvalida):
        pytest.skip("sem chave em keys/ (etapa 4)")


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


def test_bloco_z_vira_16_zeros():
    """Critério da etapa 4: o bloco conhecido descriptografa para 00 x 16."""
    chave = _chave()
    dec = Cipher(algorithms.AES(chave), modes.ECB()).decryptor()
    resultados = {p.name: dec.update(crypto.bloco_z(d)) == bytes(16) for p, d in _distintas()}
    assert all(resultados.values()), [n for n, ok in resultados.items() if not ok]
    assert len(resultados) >= 1


def test_bloco_p_vira_preenchimento_ff():
    """Na jogada atual, o segundo bloco mais frequente é o buffer de 64 KiB de 0xFF."""
    chave = _chave()
    atuais = [(p, d) for p, d in _distintas() if p.parent.name == "atual"]
    if not atuais:
        pytest.skip("sem amostras da jogada atual")
    dec = Cipher(algorithms.AES(chave), modes.ECB()).decryptor()
    for p, d in atuais:
        segundo = crypto.blocos_mais_comuns(d, 2)[1]
        assert dec.update(segundo) == b"\xff" * 16, p.name


def test_amostras_estrutura_rsav_completa():
    """Todas as amostras: RSAV, 10 seções contíguas (CODE, S000..S008), PSO completo em cada uma."""
    chave = _chave()
    for p in _amostras():
        d = an.ler(p)
        assert crypto.chave_valida(chave, d), p.name
        tp = crypto.descriptografar(d, chave)
        assert crypto.verificar_estrutura(tp) == [], p.name
        nomes = [s.nome for s in crypto.ler_rsav(tp).secoes]
        assert nomes == ["CODE"] + [f"S{i:03d}" for i in range(9)], p.name


def test_amostras_texto_plano_com_entropia_de_dados():
    """Critério da etapa 4: entropia < 6 nas regiões de dados (blocos PSIN) e no corpo."""
    chave = _chave()
    for p, d in _distintas():
        tp = crypto.descriptografar(d, chave)
        info = crypto.resumo(tp)
        assert info["entropia_corpo"] < 6, p.name
        assert info["entropia_max_psin"] < 6, p.name
        assert info["strings_ascii_6+"] > 100, p.name


def test_par_30000_30001_texto_plano_muda_pouco():
    """Com o corpo em claro, a diferença entre saves seguidos continua pequena (mesmo tamanho)."""
    chave = _chave()
    amostras = {an.nome_slot(p): p for p in _amostras()}
    if not {"SRDR30000", "SRDR30001"} <= set(amostras):
        pytest.skip("par 30000 x 30001 ausente")
    a = crypto.descriptografar(an.ler(amostras["SRDR30000"]), chave)
    b = crypto.descriptografar(an.ler(amostras["SRDR30001"]), chave)
    assert len(a) == len(b)
    bytes_dif = sum(x != y for x, y in zip(a[crypto.INICIO_CORPO:], b[crypto.INICIO_CORPO:]))
    assert 0 < bytes_dif < len(a) // 50


def test_cli_dump_real(tmp_path):
    chave = _chave()
    p, d = _distintas()[0]
    saida = io.StringIO()
    with redirect_stdout(saida):
        assert crypto.main([str(p), "--dump", str(tmp_path)]) == 0
    texto = saida.getvalue().lower()
    assert chave.hex() not in texto
    dump = tmp_path / f"{p.name}.bin"
    tp = dump.read_bytes()
    assert tp[:crypto.INICIO_CORPO] == d[:crypto.INICIO_CORPO]
    assert tp[crypto.INICIO_CORPO:crypto.INICIO_CORPO + 4] == crypto.MARCA_RSAV


def test_chave_nao_aparece_em_arquivos_versionados():
    """Regra 5: a chave (bruta, em hex ou base64) não está em nenhum arquivo versionado."""
    import base64
    chave = _chave()
    nomes = subprocess.run(["git", "ls-files", "-z"], cwd=RAIZ_PROJETO, capture_output=True,
                           check=True).stdout.decode("utf-8").split("\0")
    padroes = (chave, chave.hex().encode(), chave.hex().upper().encode(), base64.b64encode(chave))
    vazados = []
    for nome in filter(None, nomes):
        caminho = RAIZ_PROJETO / nome
        if caminho.is_file():
            conteudo = caminho.read_bytes()
            so_hex = bytes(c for c in conteudo.lower().replace(b"0x", b"") if c in b"0123456789abcdef")
            if any(x in conteudo for x in padroes) or chave.hex().encode() in so_hex:
                vazados.append(nome)
    assert vazados == []
