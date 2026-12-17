"""Etapa 5: leitura do esquema PSO (PMAP, PSCH) e dos campos tipados de cada seção.

Os casos sintéticos (tests/pso_sintetico.py) sempre rodam. Os testes com as amostras reais
são pulados sem a chave em keys/ ou sem amostras, e não imprimem bytes do save ao falhar.
"""

from __future__ import annotations

import struct

import pytest

import pso_sintetico as ps
from rdr2save import crypto, pso
from rdr2save.copiar_amostras import RAIZ_PROJETO

SAMPLES = RAIZ_PROJETO / "samples"


def _ler(tp: bytes, indice: int = 0) -> tuple[pso.Pso, pso.Leitura]:
    s = crypto.ler_rsav(tp).secoes[indice]
    p = pso.ler_pso(tp, s)
    return p, pso.campos(p)


def _por_nome(leitura: pso.Leitura) -> dict[str, pso.Campo]:
    return {c.caminho: c for c in leitura.campos}


# --- sintético -------------------------------------------------------------------------------

def test_esquema_e_pmap_sinteticos():
    tp = ps.save()
    assert crypto.verificar_estrutura(tp) == []
    p, _ = _ler(tp)
    assert p.raiz == 1 and [b.hash for b in p.blocos] == [ps.RAIZ, ps.FILHA, pso.U32, ps.PAR]
    assert p.estruturas[ps.RAIZ].tamanho == ps.TAM_RAIZ
    assert p.enums[ps.ENUM_ESTADO].valores[2] == 0xD0000002


def test_bits_altos_do_subtipo_estendem_o_offset():
    p, _ = _ler(ps.save())
    grande = next(m for m in p.estruturas[ps.RAIZ].membros if m.hash == ps.GRANDE)
    assert grande.offset == ps.OFF_GRANDE > 0xFFFF and grande.sub == 0


def test_campos_sinteticos_com_tipos_e_valores():
    tp = ps.save(code=dict(contador=42, ruido=0.25, flag=1, lista=(5, 6), fixo=(7, 8, 9),
                           valor_filha=11, estado=2, grande=-123, mapa=((0xABCD0001, 3), (0xABCD0002, 4))))
    _, lt = _ler(tp)
    assert lt.avisos == []
    c = _por_nome(lt)
    r = f"CODE:{ps.RAIZ:08x}"
    assert c[f"{r}.{ps.CONTADOR:08x}"].valor == 42 and c[f"{r}.{ps.CONTADOR:08x}"].tipo == "s32"
    assert c[f"{r}.{ps.RUIDO:08x}"].valor == 0.25
    assert c[f"{r}.{ps.FLAG:08x}"].valor == 1 and c[f"{r}.{ps.FLAG:08x}"].tipo == "bool"
    assert c[f"{r}.{ps.PTR_FILHA:08x}>{ps.FILHA:08x}.{ps.F_VALOR:08x}"].valor == 11
    assert c[f"{r}.{ps.PTR_FILHA:08x}>{ps.FILHA:08x}.{ps.F_PESO:08x}"].valor == 1.5
    assert [c[f"{r}.{ps.LISTA:08x}[{i}]"].valor for i in range(2)] == [5, 6]
    assert f"{r}.{ps.LISTA:08x}[2]" not in c
    assert [c[f"{r}.{ps.FIXO:08x}[{i}]"].valor for i in range(3)] == [7, 8, 9]
    assert c[f"{r}.{ps.NOME:08x}"].valor == "feedf00d" and c[f"{r}.{ps.NOME:08x}"].tipo == "hash"
    assert c[f"{r}.{ps.ESTADO:08x}"].valor == 2
    assert c[f"{r}.{ps.MAPA:08x}{{1}}.c2222222"].valor == 4
    assert c[f"{r}.{ps.GRANDE:08x}"].valor == -123


def test_ponteiro_usa_as_duas_palavras():
    """A LISTA aponta para o offset 0x1000 do bloco 3: só a 2ª palavra traz esse offset."""
    p, lt = _ler(ps.save(code=dict(lista=(99,))))
    campo = _por_nome(lt)[f"CODE:{ps.RAIZ:08x}.{ps.LISTA:08x}[0]"]
    assert campo.valor == 99
    assert campo.offset - p.base == p.bloco(3).offset + 0x1000
    assert pso._decodificar_ponteiro(ps.ponteiro(3, 0x1234) + b"", 0) == (3, 0x1234)
    assert pso._decodificar_ponteiro(ps.ponteiro(pso.NULO, 0), 0)[0] == pso.NULO


def test_offsets_de_campo_sao_absolutos():
    tp = ps.save(code=dict(contador=0x01020304))
    _, lt = _ler(tp)
    c = _por_nome(lt)[f"CODE:{ps.RAIZ:08x}.{ps.CONTADOR:08x}"]
    assert struct.unpack_from(">i", tp, c.offset)[0] == 0x01020304


def test_ponteiro_para_bloco_inexistente_vira_aviso():
    blocos = ps.blocos_padrao()
    raiz = bytearray(blocos[0][1])
    raiz[0x18:0x20] = ps.ponteiro(9, 0)
    blocos[0] = (ps.RAIZ, bytes(raiz))
    tp = ps.texto_plano([ps.secao(blocos, 1)])
    _, lt = _ler(tp)
    assert any("bloco 9 inexistente" in a for a in lt.avisos)


def test_pmap_com_raiz_invalida_e_recusado():
    tp = ps.texto_plano([ps.secao(ps.blocos_padrao(), 7)])
    with pytest.raises(pso.PsoInvalido):
        _ler(tp)


def test_localizar_descreve_bloco_e_elemento():
    p, _ = _ler(ps.save())
    b = p.bloco(1)
    assert pso.localizar(p, p.base + b.offset + 3) == f"CODE:bloco1({ps.RAIZ:08x})[0]+0x3"


# --- amostras reais ---------------------------------------------------------------------------

def _amostras_distintas() -> list:
    vistos, saida = set(), []
    for p in sorted(SAMPLES.glob("*/*_SRDR3*")):
        if p.suffix == ".bak" and p.with_suffix("").exists():
            continue
        dados = p.read_bytes()
        if dados not in vistos:
            vistos.add(dados)
            saida.append(p)
    return saida


@pytest.fixture(scope="module")
def chave():
    if not crypto.CHAVE_PADRAO.is_file():
        pytest.skip("sem chave em keys/")
    return crypto.carregar_chave()


@pytest.fixture(scope="module")
def amostras(chave):
    lista = _amostras_distintas()
    if not lista:
        pytest.skip("sem amostras em samples/")
    with_tp = []
    for p in lista:
        with open(p, "rb") as f:
            with_tp.append((p.name, crypto.descriptografar(f.read(), chave)))
    return with_tp


def test_amostras_todas_as_secoes_sem_avisos(amostras):
    for nome, tp in amostras:
        for s in crypto.ler_rsav(tp).secoes:
            p = pso.ler_pso(tp, s)
            lt = pso.campos(p)
            assert lt.avisos == [], f"{nome} {s.nome}: {len(lt.avisos)} avisos"
            assert len(lt.campos) > 100, f"{nome} {s.nome}"


def test_amostras_campos_sem_sobreposicao_e_caminhos_unicos(amostras):
    for nome, tp in amostras:
        for s in crypto.ler_rsav(tp).secoes:
            cs = sorted(pso.campos(pso.ler_pso(tp, s)).campos, key=lambda c: c.offset)
            sobrepostos = sum(a.offset + a.tamanho > b.offset for a, b in zip(cs, cs[1:]))
            assert sobrepostos == 0, f"{nome} {s.nome}: {sobrepostos} campos sobrepostos"
            assert len({c.caminho for c in cs}) == len(cs), f"{nome} {s.nome}: caminhos repetidos"


def test_amostras_todo_bloco_e_alcancado_a_partir_da_raiz(amostras):
    for nome, tp in amostras:
        for s in crypto.ler_rsav(tp).secoes:
            p = pso.ler_pso(tp, s)
            lt = pso.campos(p)
            sem_campo = [b.indice for b in p.blocos if not any(lt.cobertos[b.offset:b.offset + b.tamanho])]
            assert sem_campo == [], f"{nome} {s.nome}: blocos sem campo {sem_campo}"


def test_amostras_bits_altos_do_subtipo_so_na_s000(amostras):
    """Só a estrutura grande da S000 (> 64 KiB) usa o bit extra de offset."""
    _, tp = amostras[0]
    for s in crypto.ler_rsav(tp).secoes:
        p = pso.ler_pso(tp, s)
        grandes = [m for e in p.estruturas.values() for m in e.membros if m.offset > 0xFFFF]
        assert bool(grandes) == (s.nome == "S000"), s.nome
        assert all(e.tamanho > 0xFFFF for e in p.estruturas.values()
                   if any(m.offset > 0xFFFF for m in e.membros))


PUBLICADOS = {"data/campos_pso.json"}


def test_hashes_do_esquema_nao_aparecem_em_arquivos_versionados(amostras):
    """Regra 5: hashes do esquema só entram no repositório em data/campos_pso.json.

    Em 2026-12-16 ficou decidido publicar os caminhos dos campos que o exportador usa
    (PLANO.md, "Perguntas pendentes"). Eles ficam todos nesse arquivo; qualquer outro
    arquivo versionado (ou novo e não ignorado) com um hash do esquema falha aqui."""
    import re
    import subprocess

    reais = set()
    for _, tp in amostras:
        for s in crypto.ler_rsav(tp).secoes:
            p = pso.ler_pso(tp, s)
            for e in p.estruturas.values():
                reais.add(e.hash)
                reais.update(m.hash for m in e.membros)
            reais.update(p.enums)
            reais.update(b.hash for b in p.blocos)
    reais = {h for h in reais if h > 0xFFFF}
    arquivos = subprocess.run(["git", "ls-files", "-c", "-o", "--exclude-standard"], cwd=RAIZ_PROJETO,
                              capture_output=True, text=True, check=True).stdout.split()
    com_hash = set()
    for nome in arquivos:
        if nome in PUBLICADOS:
            continue
        caminho = RAIZ_PROJETO / nome
        if caminho.suffix not in (".py", ".md", ".toml", ".json", ".txt", ".html", ".js", ".css") or not caminho.is_file():
            continue
        texto = caminho.read_text(encoding="utf-8", errors="replace")
        if any(int(h, 16) in reais for h in re.findall(r"(?i)\b(?:0x)?([0-9a-f]{8})\b", texto)):
            com_hash.add(nome)
    assert not com_hash, f"hashes do esquema em: {sorted(com_hash)}"
