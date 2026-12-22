"""Etapa 6: exportador do progresso.json.

O teste mais importante (critério da etapa): com só o cabeçalho, todo campo não lido é null,
e um campo com valor exige uma entrada CONFIRMADA em docs/campos.md.

Os testes sintéticos não usam nada de save real: os hashes dos caminhos são inventados
(tests/pso_sintetico.py) e os ids dos itens são o joaat dos nomes do catálogo.
"""

from __future__ import annotations

import io
import json
import os
import re
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

import pso_sintetico as ps
from rdr2save import crypto, exportar, header, pso
from rdr2save.copiar_amostras import RAIZ_PROJETO, DestinoProibido

SAMPLES = RAIZ_PROJETO / "samples"
CAMPOS_MD = RAIZ_PROJETO / "docs" / "campos.md"
I18N = RAIZ_PROJETO / "data" / "i18n" / "pt-BR.json"
CAB = header.interpretar_titulo("Teste de Missão (12.5%) - 01/02/26 10:00:00")
FONTE = {"arquivo": "sintetico", "sha1": "0" * 40, "tamanho": 0, "data_arquivo": "2026-01-02T00:00:00",
         "versao_parser": "teste", "gerado_em": "2026-01-02T00:00:00"}


# --- utilidades --------------------------------------------------------------------------------

def status_campos_md() -> dict[str, str]:
    """id do campo -> texto da coluna Status da tabela de docs/campos.md."""
    status = {}
    for linha in CAMPOS_MD.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*`([a-z0-9_]+)`\s*\|", linha)
        if m:
            colunas = [c.strip() for c in linha.strip().strip("|").split("|")]
            status[m.group(1)] = colunas[5]
    return status


def confirmado(status: str) -> bool:
    return status.startswith("**CONFIRMADO**")


def todos_os_valores(progresso: dict):
    """(grupo, item) de todos os itens, mais os valores do corpo em 'geral'."""
    for c in progresso["categorias"]:
        for g in c["grupos"]:
            for it in g["itens"]:
                yield g, it


def leitura_cheia() -> exportar.Leitura:
    j = exportar.joaat
    return exportar.Leitura(
        inventario={j("DOCUMENT_CIG_CARD_INV_8"): 1, j("DOCUMENT_CIG_CARD_HOR_11"): 2, j("item_qualquer"): 5,
                    0xABCDEF01: 12345},
        dinheiro=12345,
        compendios={"compendio_animais": {j("cmpndm_bear"): True, j("cmpndm_cat"): False},
                    "compendio_plantas": {j("herb_oregano"): True, j("herb_ghost_orchid"): False, 0xABCDEF02: True}},
        icones_ativos={j("MAP_COLLECTABLE_ROCK_CARVING_00"), j("MAP_ANIMAL_LEGENDARY_BEAR_CROSS"),
                       j("MAP_COLLECTABLE_DREAMCATCHER_18")},
        icones_inativos={j("MAP_COLLECTABLE_ROCK_CARVING_01"), j("MAP_ANIMAL_LEGENDARY_WOLF_CROSS")},
    )


def _itens(progresso: dict) -> dict[str, bool | None]:
    return {it["id"]: it["concluido"] for _, it in todos_os_valores(progresso)}


def _grupo(progresso: dict, gid: str) -> dict:
    return next(g for c in progresso["categorias"] for g in c["grupos"] if g["id"] == gid)


# --- critério: só cabeçalho => tudo null --------------------------------------------------------

def test_so_cabecalho_todo_campo_nao_lido_e_null():
    p = exportar.montar(CAB, FONTE, exportar.carregar_catalogo(), None, "desligado")
    exportar.validar(p)
    assert p["cabecalho"]["missao"] == "Teste de Missão" and p["geral"]["percentual"] == 12.5
    assert p["geral"] == {"percentual": 12.5, "tempo_de_jogo": None, "dinheiro_centavos": None, "honra": None}
    assert p["leitura"] == {"corpo": "desligado", "campos_lidos": []}
    for g, it in todos_os_valores(p):
        assert it["concluido"] is None and it["medalha"] is None
    for c in p["categorias"]:
        assert c["concluidos"] is None
        for g in c["grupos"]:
            assert g["lido"] is False and g["concluidos"] is None
            assert g.get("registros_no_save") is None and g.get("registrados_no_save") is None


def test_valor_preenchido_exige_campo_confirmado_em_campos_md():
    status = status_campos_md()
    p = exportar.montar(CAB, FONTE, exportar.carregar_catalogo(), leitura_cheia(), "lido")
    exportar.validar(p)
    assert p["leitura"]["campos_lidos"], "a leitura sintética deveria preencher campos"
    for campo in p["leitura"]["campos_lidos"]:
        assert campo in status, f"{campo} não está em docs/campos.md"
        assert confirmado(status[campo]), f"{campo} não está CONFIRMADO em docs/campos.md"
    for g, it in todos_os_valores(p):
        if it["concluido"] is not None:
            assert g["campo"] in p["leitura"]["campos_lidos"]
    if p["geral"]["dinheiro_centavos"] is not None:
        assert exportar.CAMPO_DINHEIRO in p["leitura"]["campos_lidos"]


def test_todo_grupo_com_fonte_aponta_campo_confirmado():
    """Garantia estática: o catálogo só liga uma fonte a campos CONFIRMADOS."""
    status = status_campos_md()
    for cat in exportar.carregar_catalogo():
        for g in cat["grupos"]:
            if g["fonte"] is None:
                assert g["campo"] is None and all("chave" not in i for i in g["itens"])
                continue
            assert g["fonte"] in exportar.FONTES
            for campo in (g["campo"], exportar.CAMPO_DA_FONTE[g["fonte"]]):
                if campo is not None:
                    assert confirmado(status.get(campo, "")), f"{g['id']}: {campo} não CONFIRMADO"
            assert g["campo"] is not None
            assert all(i.get("chave") for i in g["itens"])
    assert confirmado(status[exportar.CAMPO_DINHEIRO])


# --- montagem ---------------------------------------------------------------------------------

def test_estado_dos_itens_por_fonte():
    p = exportar.montar(CAB, FONTE, exportar.carregar_catalogo(), leitura_cheia(), "lido")
    itens = _itens(p)
    # inventário: possuir = True; ausente = False (o inventário foi lido)
    assert itens["carta_inv_08"] is True and itens["carta_hor_11"] is True and itens["carta_act_01"] is False
    # ícone do mapa: ativo = True, inativo = False, em nenhuma lista = null
    assert itens["escultura_rupestre_01"] is True
    assert itens["escultura_rupestre_02"] is False
    assert itens["escultura_rupestre_03"] is None
    assert itens["lendario_urso"] is True and itens["lendario_lobo"] is False and itens["lendario_puma"] is None
    # compêndio: registrado; fora da lista do save = null
    assert itens["animal_bear"] is True and itens["animal_cat"] is False and itens["animal_boar"] is None
    assert p["geral"]["dinheiro_centavos"] == 12345
    cartas = _grupo(p, "cartas_de_cigarro")
    assert (cartas["total"], cartas["concluidos"], cartas["lido"]) == (144, 2, True)
    esc = _grupo(p, "esculturas_rupestres")
    assert (esc["total"], esc["concluidos"]) == (10, 1)
    comp = _grupo(p, "compendio_animais")
    assert (comp["registros_no_save"], comp["registrados_no_save"], comp["concluidos"]) == (2, 1, 1)
    # cada lista do compêndio é lida separada: as plantas não se misturam com os animais
    assert itens["planta_oregano"] is True and itens["planta_ghost_orchid"] is False
    assert itens["planta_yarrow"] is None
    plantas = _grupo(p, "compendio_plantas")
    assert (plantas["registros_no_save"], plantas["registrados_no_save"], plantas["concluidos"]) == (3, 2, 1)
    cav = _grupo(p, "compendio_cavalos")
    assert cav["lido"] is False and cav["registros_no_save"] is None and cav["concluidos"] is None
    assert {"compendio_animais", "compendio_plantas"} <= set(p["leitura"]["campos_lidos"])
    assert "compendio_cavalos" not in p["leitura"]["campos_lidos"]
    sonhos = _grupo(p, "apanhadores_de_sonhos")
    assert itens["apanhador_de_sonhos_19"] is True and (sonhos["total"], sonhos["concluidos"]) == (21, 1)
    # peixes lendários: catálogo sem leitura (campo ainda HIPÓTESE)
    assert _grupo(p, "peixes_lendarios")["concluidos"] is None and _grupo(p, "peixes_lendarios")["total"] == 13
    assert _grupo(p, "desafios_bandido")["concluidos"] is None
    assert _grupo(p, "missoes_historia")["total"] is None


def test_inventario_sem_dinheiro_deixa_dinheiro_null():
    lt = leitura_cheia()
    lt.dinheiro = None
    p = exportar.montar(CAB, FONTE, exportar.carregar_catalogo(), lt, "lido")
    assert p["geral"]["dinheiro_centavos"] is None
    assert exportar.CAMPO_DINHEIRO not in p["leitura"]["campos_lidos"]


def test_fonte_desconhecida_no_catalogo_e_erro():
    cat = [{"categoria": "x", "ordem": 1, "grupos": [
        {"id": "g", "campo": "c", "fonte": "palpite", "itens": [{"id": "i", "chave": "k"}]}]}]
    with pytest.raises(ValueError):
        exportar.montar(CAB, FONTE, cat, leitura_cheia(), "lido")


# --- catálogo e i18n ----------------------------------------------------------------------------

def test_catalogo_ids_unicos_e_nomes_em_pt_br():
    i18n = json.loads(I18N.read_text(encoding="utf-8"))
    ids = []
    for cat in exportar.carregar_catalogo():
        assert cat["categoria"] in i18n["categorias"]
        for g in cat["grupos"]:
            ids.append(g["id"])
            assert g["id"] in i18n["nomes"], g["id"]
            for it in g["itens"]:
                ids.append(it["id"])
                assert it["id"] in i18n["nomes"], it["id"]
                if "conjunto" in it:
                    assert it["conjunto"] in i18n["nomes"]
    assert len(ids) == len(set(ids)), "ids repetidos no catálogo"
    assert all(re.fullmatch(r"[a-z0-9_]+", i) for i in ids)


def test_catalogo_declara_o_minimo_do_100_de_cada_grupo():
    """Todo grupo diz quanto conta para o 100% (0 = não conta; null = ainda não se sabe o número)."""
    for cat in exportar.carregar_catalogo():
        for g in cat["grupos"]:
            assert "minimo_100" in g, g["id"]
            m = g["minimo_100"]
            assert m is None or (isinstance(m, int) and not isinstance(m, bool) and m >= 0), g["id"]
            # no compêndio, a referência é a lista do save (registros_no_save): o catálogo pode
            # nomear menos itens que o mínimo (ex.: armas e equipamentos ainda sem todos os nomes)
            if m is not None and g["itens"] and g["fonte"] != "compendio":
                assert m <= len(g["itens"]), f"{g['id']}: mínimo maior que o catálogo"


def test_minimos_do_100_conhecidos():
    m = {g["id"]: g["minimo_100"] for c in exportar.carregar_catalogo() for g in c["grupos"]}
    assert (m["cartas_de_cigarro"], m["compendio_animais"], m["animais_lendarios"]) == (12, 50, 5)
    assert (m["estranhos"], m["esconderijos_de_gangue"], m["melhorias_acampamento"]) == (10, 6, 0)
    assert all(m[g] == 10 for g in m if g.startswith("desafios_"))
    p = exportar.montar(CAB, FONTE, exportar.carregar_catalogo(), None, "desligado")
    assert _grupo(p, "ossos_dinossauro")["minimo_100"] == 30
    ordens = [c["ordem"] for c in exportar.carregar_catalogo()]
    assert len(ordens) == len(set(ordens)), "duas categorias com a mesma ordem"


def test_catalogo_sem_hashes():
    """O catálogo guarda nomes internos, nunca hashes (o joaat é calculado em tempo de execução)."""
    for p in list((RAIZ_PROJETO / "data").rglob("*.json")) + [exportar.SCHEMA]:
        if p == exportar.CAMPOS_PADRAO:      # o único arquivo com caminhos (hashes) do esquema
            continue
        texto = p.read_text(encoding="utf-8")
        assert not re.search(r"(?i)\b(?:0x)?[0-9a-f]{8}\b", texto), p.name


def test_chaves_do_catalogo_tem_hashes_distintos():
    chaves = [it["chave"] for c in exportar.carregar_catalogo() for g in c["grupos"] for it in g["itens"]
              if "chave" in it]
    assert len({exportar.joaat(k) for k in chaves}) == len(chaves)


def test_mapa_publicado_tem_as_listas_do_exportador():
    mapa = exportar.carregar_mapa_local(exportar.CAMPOS_PADRAO)
    assert mapa.inventario and mapa.id_dinheiro is not None
    assert set(mapa.compendios) == {"compendio_animais", "compendio_plantas", "compendio_cavalos",
                                    "compendio_peixes", "compendio_armas", "compendio_equipamentos"}
    assert mapa.icones_ativos and mapa.icones_inativos
    assert {x.secao for x in mapa.listas()} == {"CODE"}
    # todo grupo do compêndio com fonte tem a sua lista no mapa publicado
    for cat in exportar.carregar_catalogo():
        for g in cat["grupos"]:
            if g["fonte"] == "compendio":
                assert g["campo"] in mapa.compendios, g["id"]


def test_joaat_valores_conhecidos():
    assert exportar.joaat("a") == 0xCA2E9442
    assert exportar.joaat("A") == exportar.joaat("a")


# --- leitura do corpo (campos sintéticos) -------------------------------------------------------

def _campo(caminho: str, valor) -> tuple[str, pso.Campo]:
    return caminho, pso.Campo(caminho, "x", 0, 1, valor)


def test_ler_corpo_com_registros_sinteticos():
    j = exportar.joaat
    inv = "CODE:aaaa0001.aaaa0002>aaaa0003.aaaa0004"
    comp = "CODE:bbbb0001.bbbb0002"
    at, ina = "CODE:cccc0001.cccc0002", "CODE:cccc0001.cccc0003"
    campos = dict([
        # inventário com elementos de tipos diferentes (ponteiro polimórfico)
        _campo(f"{inv}[0]>dddd0001.eeee0001", f"{j('DOCUMENT_CIG_CARD_INV_8'):08x}"),
        _campo(f"{inv}[0]>dddd0001.eeee0002", 1),
        _campo(f"{inv}[1]>dddd0002.eeee0001", "ffff0001"),
        _campo(f"{inv}[1]>dddd0002.eeee0002", 4321),
        _campo(f"{inv}[1]>dddd0002.eeee0003", "ignorado"),
        _campo(f"{comp}[0].eeee0010", f"{j('cmpndm_bear'):08x}"),
        _campo(f"{comp}[0].eeee0011", 0),
        _campo(f"{comp}[0].eeee0012", 1),
        _campo(f"{at}[0]", j("MAP_COLLECTABLE_ROCK_CARVING_00")),
        _campo(f"{ina}[0]", j("MAP_COLLECTABLE_ROCK_CARVING_01")),
        _campo("CODE:outra.coisa[0]", 99),
    ])
    mapa = exportar.MapaLocal(
        inventario=exportar._lista(inv + "[]>dddd0001", {"id": "eeee0001", "valor": "eeee0002"}),
        id_dinheiro=0xFFFF0001,
        compendios={"compendio_animais": exportar._lista(comp + "[]", {"id": "eeee0010", "registrado": "eeee0012"})},
        icones_ativos=exportar._lista(at + "[]", {"id": ""}),
        icones_inativos=exportar._lista(ina + "[]", {"id": ""}),
    )
    lt = exportar.ler_corpo({"CODE": campos}, mapa)
    assert lt.inventario == {j("DOCUMENT_CIG_CARD_INV_8"): 1, 0xFFFF0001: 4321}
    assert lt.dinheiro == 4321
    assert lt.compendios == {"compendio_animais": {j("cmpndm_bear"): True}}
    assert lt.icones_ativos == {j("MAP_COLLECTABLE_ROCK_CARVING_00")}
    assert lt.icones_inativos == {j("MAP_COLLECTABLE_ROCK_CARVING_01")}


def test_ler_corpo_sem_registros_deixa_null():
    mapa = exportar.MapaLocal(inventario=exportar._lista("CODE:x.y[]", {"id": "eeee0001", "valor": "eeee0002"}))
    lt = exportar.ler_corpo({"CODE": {}}, mapa)
    assert lt == exportar.Leitura()


def test_mapa_local_ausente_ou_incompleto(tmp_path):
    assert exportar.carregar_mapa_local(tmp_path / "nao_existe.json").vazio
    parcial = tmp_path / "campos.json"
    parcial.write_text(json.dumps({"campos": {
        "icones_mapa": {"ativos": "CODE:a.b[]", "inativos": "CODE:a.c[]"},
        "compendio_animais": {"lista": "CODE:a.d[]", "id_membro": "eeee0001",
                              "flags_significado": {"eeee0002": "registrado", "eeee0003": "estudado"}},
        "inventario_quantidade": {"lista": "CODE:a.e[]"},       # incompleto: ignorado
    }}), encoding="utf-8")
    mapa = exportar.carregar_mapa_local(parcial)
    assert mapa.inventario is None and mapa.id_dinheiro is None
    assert set(mapa.compendios) == {"compendio_animais"}
    assert mapa.compendios["compendio_animais"].membros == {"id": "eeee0001", "registrado": "eeee0002"}
    assert mapa.icones_ativos.prefixo == "CODE:a.b" and mapa.icones_inativos.prefixo == "CODE:a.c"


# --- exportar() de ponta a ponta com save sintético cifrado ----------------------------------------

def _cifrar(tp: bytes, chave: bytes) -> bytes:
    enc = Cipher(algorithms.AES(chave), modes.ECB()).encryptor()
    return tp[:crypto.INICIO_CORPO] + enc.update(tp[crypto.INICIO_CORPO:])


@pytest.fixture
def sintetico(tmp_path):
    """Save sintético cifrado em que a LISTA da raiz faz o papel dos ícones ativos e o FIXO
    (u16, sem nenhum joaat) o dos inativos. Chave aleatória e mapa local inventado."""
    j = exportar.joaat
    tp = ps.save(code={"lista": (j("MAP_COLLECTABLE_ROCK_CARVING_00"), j("MAP_COLLECTABLE_ROCK_CARVING_05"), 7)})
    chave = os.urandom(32)
    save = tmp_path / "SINTETICO"
    save.write_bytes(_cifrar(tp, chave))
    arq_chave = tmp_path / "chave.key"
    arq_chave.write_bytes(chave)
    mapa = tmp_path / "campos.local.json"
    mapa.write_text(json.dumps({"campos": {"icones_mapa": {
        "ativos": f"CODE:{ps.RAIZ:08x}.{ps.LISTA:08x}[]", "inativos": f"CODE:{ps.RAIZ:08x}.{ps.FIXO:08x}[]"}}}),
        encoding="utf-8")
    return save, arq_chave, mapa


def test_exportar_ponta_a_ponta_sintetico(sintetico):
    save, chave, mapa = sintetico
    p = exportar.exportar(save, chave, mapa)
    exportar.validar(p)
    assert p["leitura"]["corpo"] == "lido"
    assert p["cabecalho"]["missao"] == "Teste" and p["cabecalho"]["percentual"] == 1.0
    itens = _itens(p)
    assert itens["escultura_rupestre_01"] is True and itens["escultura_rupestre_06"] is True
    assert itens["escultura_rupestre_02"] is None          # em nenhuma lista
    assert itens["carta_inv_08"] is None                   # inventário não mapeado
    assert p["geral"]["dinheiro_centavos"] is None
    assert set(p["leitura"]["campos_lidos"]) == {"esculturas_rupestres", "icones_mapa"}


def test_exportar_estados_do_corpo(sintetico, tmp_path):
    save, chave, mapa = sintetico
    assert exportar.exportar(save, None, None)["leitura"]["corpo"] == "desligado"
    assert exportar.exportar(save, tmp_path / "sem.key", mapa)["leitura"]["corpo"] == "sem_chave"
    assert exportar.exportar(save, chave, tmp_path / "sem.json")["leitura"]["corpo"] == "sem_mapa_local"
    outra = tmp_path / "outra.key"
    outra.write_bytes(os.urandom(32))
    p = exportar.exportar(save, outra, mapa)
    assert p["leitura"]["corpo"] == "chave_nao_confere"
    assert all(it["concluido"] is None for _, it in todos_os_valores(p))
    assert p["cabecalho"]["percentual"] == 1.0


def test_exportar_so_abre_o_save_em_rb(sintetico, monkeypatch):
    save, chave, mapa = sintetico
    modos = []
    abrir = open

    def espiao(arquivo, modo="r", *a, **k):
        if Path(arquivo).resolve() == save.resolve():
            modos.append(modo)
        return abrir(arquivo, modo, *a, **k)

    monkeypatch.setattr("builtins.open", espiao)
    exportar.exportar(save, chave, mapa)
    assert modos and set(modos) == {"rb"}


def test_cli_grava_json_valido_e_recusa_profiles(sintetico, tmp_path):
    save, chave, mapa = sintetico
    saida = tmp_path / "out" / "progresso.json"
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert exportar.main([str(save), "-o", str(saida), "--chave", str(chave), "--campos", str(mapa)]) == 0
    p = json.loads(saida.read_text(encoding="utf-8"))
    exportar.validar(p)
    assert "esculturas_rupestres: 2/10" in buf.getvalue()
    with pytest.raises(DestinoProibido):
        exportar.main([str(save), "-o", str(tmp_path / "Profiles" / "x.json"), "--so-cabecalho"])
    assert not (tmp_path / "Profiles").exists()


# --- amostras reais (puladas sem samples/, chave ou mapa local) -------------------------------------

def _amostra(rel: str) -> Path:
    p = SAMPLES / rel
    if not p.is_file():
        pytest.skip(f"amostra ausente: {rel}")
    return p


def _corpo_disponivel():
    if not crypto.CHAVE_PADRAO.is_file() or exportar.carregar_mapa_local().vazio:
        pytest.skip("chave em keys/ ou data/campos_pso.json ausente")


def test_amostra_so_cabecalho_tudo_null():
    p = exportar.exportar(_amostra("atual/2026-12-10_SRDR30015"), None, None)
    exportar.validar(p)
    assert (p["cabecalho"]["missao"], p["cabecalho"]["percentual"], p["cabecalho"]["autosave"]) == \
        ("Arcádia para Amadores", 39.1, True)
    assert p["cabecalho"]["data"].startswith("2026-12-10T")
    assert p["leitura"]["campos_lidos"] == [] and p["geral"]["dinheiro_centavos"] is None
    assert all(it["concluido"] is None for _, it in todos_os_valores(p))


def test_amostra_atual_com_corpo():
    save = _amostra("atual/2026-12-10_SRDR30015")
    _corpo_disponivel()
    p = exportar.exportar(save)
    exportar.validar(p)
    status = status_campos_md()
    assert p["leitura"]["corpo"] == "lido"
    assert all(confirmado(status[c]) for c in p["leitura"]["campos_lidos"])
    # números já registrados no PROGRESSO.md (relato do jogador)
    assert _grupo(p, "esculturas_rupestres")["concluidos"] == 10
    lend = _grupo(p, "animais_lendarios")
    assert (lend["total"], lend["concluidos"]) == (16, 12)
    itens = _itens(p)
    assert all(itens[f"lendario_{x}"] is False for x in ("jacare", "puma", "antilocapra", "bisao_tatanka"))
    # todo animal do catálogo do compêndio existe na lista do save atual
    comp = _grupo(p, "compendio_animais")
    assert all(it["concluido"] is not None for it in comp["itens"])
    assert comp["registros_no_save"] == 178
    # ícones: todo item do catálogo de colecionáveis do mapa está em uma das listas
    for gid in ("esculturas_rupestres", "ossos_dinossauro", "animais_lendarios"):
        assert all(it["concluido"] is not None for it in _grupo(p, gid)["itens"])
    assert isinstance(p["geral"]["dinheiro_centavos"], int)


def test_cartas_sobem_uma_por_maco_nos_pares_da_sessao_2():
    """Sessão 2: S1 -> S2 (1 maço, 1 carta) -> S3 (1 maço, 1 carta)."""
    saves = [_amostra(f"pares/2026-12-16_{s}") for s in ("SRDR30010", "SRDR30012", "SRDR30011")]
    _corpo_disponivel()
    n = [_grupo(exportar.exportar(s), "cartas_de_cigarro")["concluidos"] for s in saves]
    assert n[1] - n[0] == 1 and n[2] - n[1] == 1


def test_amostra_do_dia_16_bate_com_o_jogo():
    """Contagens do save do dia 16 conferidas pelo jogador no jogo em 2026-12-21 (docs/campos.md).
    Os números ficam em samples/esperado.json (regra 5), na chave "contagens"."""
    save = _amostra("atual/2026-12-16_SRDR30015")
    _corpo_disponivel()
    esperado = json.loads((SAMPLES / "esperado.json").read_text(encoding="utf-8")).get("contagens", {})
    if "atual/2026-12-16_SRDR30015" not in esperado:
        pytest.skip("contagens do dia 16 ausentes em samples/esperado.json")
    p = exportar.exportar(save)
    exportar.validar(p)
    for gid, (registrados, registros, concluidos) in esperado["atual/2026-12-16_SRDR30015"].items():
        g = _grupo(p, gid)
        if registros is not None:
            assert (g["registrados_no_save"], g["registros_no_save"]) == (registrados, registros), gid
        assert g["concluidos"] == concluidos, gid
    # todo item nomeado das listas novas existe no save
    for gid in ("compendio_plantas", "compendio_cavalos", "compendio_peixes", "compendio_armas",
                "compendio_equipamentos", "apanhadores_de_sonhos"):
        assert all(it["concluido"] is not None for it in _grupo(p, gid)["itens"]), gid
