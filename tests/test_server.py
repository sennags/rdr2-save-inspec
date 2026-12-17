"""Etapa 7: site local (server/app.py e web/).

Critério da etapa: GET /api/progresso devolve 200 com o JSON e POST /api/recarregar atualiza a
data de geração. Os testes sintéticos usam saves só com cabeçalho, numa pasta temporária, e um
copiador falso: nenhum teste copia da pasta de saves real.
"""

from __future__ import annotations

import builtins
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rdr2save import exportar
from rdr2save.copiar_amostras import RAIZ_PROJETO
from server import app as servidor

SAMPLES = RAIZ_PROJETO / "samples"
LOCAL = "http://127.0.0.1"


def save_so_cabecalho(pasta: Path, nome: str, titulo: str) -> Path:
    dados = b"\x00\x00\x00\x04" + titulo.encode("utf-16-le") + b"\x00\x00"
    dados = dados.ljust(0x110, b"\x00") + bytes(64)
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / nome).write_bytes(dados)
    return pasta / nome


@pytest.fixture
def amb(tmp_path):
    """Pasta de amostras falsa com 2 saves da jogada atual, 1 .bak e 1 de outra jogada."""
    amostras = tmp_path / "samples"
    save_so_cabecalho(amostras / "atual", "2026-01-02_SRDR30000", "Missão Antiga (10.0%) - 01/02/26 10:00:00")
    save_so_cabecalho(amostras / "atual", "2026-01-05_SRDR30015",
                      "(Salvamento Automático) Missão Nova (12.5%) - 01/05/26 21:30:00")
    save_so_cabecalho(amostras / "atual", "2026-01-05_SRDR30015.bak", "Bak (1.0%) - 01/09/26 10:00:00")
    save_so_cabecalho(amostras / "outras", "2026-01-09_SRDR30003", "Outra Jogada (90.0%) - 01/09/26 10:00:00")
    chamadas = []

    def copiar_falso(config, destino):
        chamadas.append((config, destino))
        return {"copiado": True, "motivo": None, "arquivos": []}

    aj = servidor.Ajustes(amostras=amostras, saida=tmp_path / "saida" / "progresso.json", chave=None,
                          campos=None, config=tmp_path / "config.local.toml", copiar=copiar_falso)
    cliente = TestClient(servidor.criar_app(aj), base_url=LOCAL)
    return cliente, aj, chamadas


# --- critério da etapa ---------------------------------------------------------------------

def test_get_progresso_devolve_200_com_json_valido(amb):
    cliente, aj, _ = amb
    r = cliente.get("/api/progresso")
    assert r.status_code == 200
    p = r.json()
    exportar.validar(p)
    assert p["fonte"]["arquivo"] == "2026-01-05_SRDR30015"     # o mais recente
    assert p["cabecalho"]["missao"] == "Missão Nova" and p["cabecalho"]["percentual"] == 12.5
    assert p["cabecalho"]["autosave"] is True
    assert json.loads(aj.saida.read_text(encoding="utf-8")) == p   # também grava o progresso.json


def test_so_cabecalho_tudo_null(amb):
    cliente, _, _ = amb
    p = cliente.get("/api/progresso").json()
    assert p["leitura"] == {"corpo": "desligado", "campos_lidos": []}
    assert p["geral"]["dinheiro_centavos"] is None
    for c in p["categorias"]:
        for g in c["grupos"]:
            assert g["concluidos"] is None and not g["lido"]
            assert all(i["concluido"] is None for i in g["itens"])


def test_recarregar_atualiza_a_data_de_geracao(amb):
    cliente, aj, chamadas = amb
    antes = cliente.get("/api/progresso").json()["fonte"]["gerado_em"]
    time.sleep(1.1)   # gerado_em tem resolução de segundos
    assert cliente.get("/api/progresso").json()["fonte"]["gerado_em"] == antes   # cache
    r = cliente.post("/api/recarregar")
    assert r.status_code == 200
    depois = r.json()
    assert depois["fonte"]["gerado_em"] > antes
    assert depois["recarga"]["copiado"] is True
    assert chamadas == [(aj.config, aj.amostras)]
    assert cliente.get("/api/progresso").json()["fonte"]["gerado_em"] == depois["fonte"]["gerado_em"]
    exportar.validar({k: v for k, v in depois.items() if k != "recarga"})


def test_recarregar_pega_save_novo_copiado(amb):
    cliente, aj, _ = amb

    def copiar_com_save_novo(config, destino):
        save_so_cabecalho(destino / "atual", "2026-01-07_SRDR30015", "Missão Mais Nova (13.0%) - 01/07/26 09:00:00")
        return {"copiado": True, "motivo": None, "arquivos": ["atual/2026-01-07_SRDR30015"]}

    aj.copiar = copiar_com_save_novo
    assert cliente.get("/api/progresso").json()["cabecalho"]["missao"] == "Missão Nova"
    p = cliente.post("/api/recarregar").json()
    assert p["cabecalho"]["missao"] == "Missão Mais Nova"
    # com um save escolhido, a recarga mantém a escolha
    p = cliente.post("/api/recarregar", params={"save": "2026-01-02_SRDR30000"}).json()
    assert p["cabecalho"]["missao"] == "Missão Antiga"


# --- seletor de saves ------------------------------------------------------------------------

def test_saves_lista_so_a_jogada_atual_sem_bak(amb):
    cliente, _, _ = amb
    saves = cliente.get("/api/saves").json()
    assert [s["nome"] for s in saves] == ["2026-01-05_SRDR30015", "2026-01-02_SRDR30000"]
    assert saves[0]["percentual"] == 12.5 and saves[0]["autosave"] is True


def test_seletor_escolhe_o_save(amb):
    cliente, _, _ = amb
    p = cliente.get("/api/progresso", params={"save": "2026-01-02_SRDR30000"}).json()
    assert p["cabecalho"]["missao"] == "Missão Antiga"


@pytest.mark.parametrize("nome", ["../outras/2026-01-09_SRDR30003", "2026-01-05_SRDR30015.bak",
                                  "2026-01-09_SRDR30003", "..", "C:\\Windows\\win.ini"])
def test_save_fora_da_lista_e_recusado(amb, nome):
    cliente, _, _ = amb
    assert cliente.get("/api/progresso", params={"save": nome}).status_code == 404


def test_sem_saves_da_404(tmp_path):
    aj = servidor.Ajustes(amostras=tmp_path, saida=tmp_path / "p.json", chave=None, campos=None,
                          copiar=lambda c, d: {"copiado": False, "motivo": "sem_config", "arquivos": []})
    cliente = TestClient(servidor.criar_app(aj), base_url=LOCAL)
    assert cliente.get("/api/saves").json() == []
    assert cliente.get("/api/progresso").status_code == 404


# --- regra 1 e servidor só local ---------------------------------------------------------------

def test_saves_so_abertos_em_rb(amb, monkeypatch):
    cliente, aj, _ = amb
    abertos = []
    original = builtins.open

    def espiao(arquivo, modo="r", *a, **k):
        if Path(arquivo).resolve().is_relative_to(aj.amostras.resolve()):
            abertos.append(modo)
        return original(arquivo, modo, *a, **k)

    monkeypatch.setattr(builtins, "open", espiao)
    cliente.get("/api/saves")
    cliente.get("/api/progresso")
    cliente.post("/api/recarregar")
    assert abertos and set(abertos) == {"rb"}


def test_saida_em_profiles_e_recusada(amb, tmp_path):
    from rdr2save.copiar_amostras import DestinoProibido
    _, aj, _ = amb
    aj.saida = tmp_path / "Profiles" / "X" / "progresso.json"
    cliente = TestClient(servidor.criar_app(aj), base_url=LOCAL, raise_server_exceptions=True)
    with pytest.raises(DestinoProibido):
        cliente.get("/api/progresso")
    assert not (tmp_path / "Profiles").exists()


def test_copiar_do_config_sem_config_nao_copia(tmp_path):
    r = servidor.copiar_do_config(tmp_path / "nao_existe.toml", tmp_path / "samples")
    assert r == {"copiado": False, "motivo": "sem_config", "arquivos": []}
    assert not (tmp_path / "samples").exists()


def test_copiar_do_config_lista_so_copias_novas(tmp_path):
    saves = tmp_path / "Profiles" / "PERFIL"
    save_so_cabecalho(saves, "SRDR30000", "Missão (1.0%) - 01/02/26 10:00:00")
    cfg = tmp_path / "config.local.toml"
    cfg.write_text(f"[caminhos]\nsaves = '{saves}'\n\n[amostras]\natual = [\"SRDR30000\"]\n", encoding="utf-8")
    destino = tmp_path / "samples"
    primeira = servidor.copiar_do_config(cfg, destino)
    assert primeira["copiado"] and len(primeira["arquivos"]) == 1 and primeira["arquivos"][0].startswith("atual/")
    assert servidor.copiar_do_config(cfg, destino)["arquivos"] == []     # nada mudou: nada novo


def test_host_externo_e_recusado(amb):
    cliente, aj, _ = amb
    externo = TestClient(cliente.app, base_url="http://192.168.0.10")
    assert externo.get("/api/saves").status_code == 400
    assert TestClient(cliente.app, base_url="http://localhost:8000").get("/api/saves").status_code == 200


def test_main_escuta_so_em_127_0_0_1(monkeypatch):
    import uvicorn
    chamado = {}
    monkeypatch.setattr(uvicorn, "run", lambda alvo, **k: chamado.update(k, alvo=alvo))
    assert servidor.main(["--porta", "8123"]) == 0
    assert chamado == {"host": "127.0.0.1", "port": 8123, "alvo": "server.app:app"}
    assert servidor.main(["--so-cabecalho"]) == 0
    assert chamado["host"] == "127.0.0.1" and not isinstance(chamado["alvo"], str)


# --- web e i18n ----------------------------------------------------------------------------------

class _Textos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.textos, self.chaves, self._pilha = [], [], []

    def handle_starttag(self, tag, attrs):
        self._pilha.append(tag)
        self.chaves += [v for k, v in attrs if k == "data-t"]

    def handle_endtag(self, tag):
        if self._pilha:
            self._pilha.pop()

    def handle_data(self, data):
        if data.strip() and (not self._pilha or self._pilha[-1] not in {"title", "script", "style"}):
            self.textos.append(data.strip())


def test_html_sem_texto_fixo_e_chaves_de_i18n_existem():
    html = (RAIZ_PROJETO / "web" / "index.html").read_text(encoding="utf-8")
    p = _Textos()
    p.feed(html)
    assert p.textos == [], f"texto fixo no HTML: {p.textos}"
    i18n = json.loads((RAIZ_PROJETO / "data" / "i18n" / "pt-BR.json").read_text(encoding="utf-8"))
    js = (RAIZ_PROJETO / "web" / "app.js").read_text(encoding="utf-8")
    usadas = set(p.chaves) | set(re.findall(r'\bt\("([a-z0-9_]+)"\)', js))
    usadas |= {"corpo_" + e for e in ("lido", "desligado", "sem_chave", "sem_mapa_local",
                                       "chave_nao_confere", "formato_inesperado")}
    faltando = usadas - i18n["interface"].keys()
    assert not faltando, f"textos sem tradução: {sorted(faltando)}"


def test_estaticos_e_i18n_servidos(amb):
    cliente, _, _ = amb
    r = cliente.get("/")
    assert r.status_code == 200 and 'src="app.js"' in r.text
    assert cliente.get("/app.js").status_code == 200 and cliente.get("/style.css").status_code == 200
    i18n = cliente.get("/api/i18n").json()
    assert i18n["idioma"] == "pt-BR" and i18n["interface"]["recarregar"]


def test_todo_item_do_catalogo_tem_nome_na_interface(amb):
    cliente, _, _ = amb
    nomes = cliente.get("/api/i18n").json()
    p = cliente.get("/api/progresso").json()
    for c in p["categorias"]:
        assert c["id"] in nomes["categorias"]
        for g in c["grupos"]:
            assert g["id"] in nomes["nomes"], g["id"]
            for it in g["itens"]:
                assert it["id"] in nomes["nomes"], it["id"]
                if "conjunto" in it:
                    assert it["conjunto"] in nomes["nomes"]


# --- com a amostra real (pulados sem ela) -------------------------------------------------------

def _amostra_atual() -> str:
    alvos = sorted((SAMPLES / "atual").glob("*_SRDR30015")) if (SAMPLES / "atual").is_dir() else []
    if not alvos:
        pytest.skip("amostra SRDR30015 ausente")
    return alvos[-1].name


def test_amostra_so_cabecalho(tmp_path):
    nome = _amostra_atual()
    aj = servidor.Ajustes(saida=tmp_path / "progresso.json", chave=None, campos=None,
                          copiar=lambda c, d: {"copiado": False, "motivo": "sem_config", "arquivos": []})
    p = TestClient(servidor.criar_app(aj), base_url=LOCAL).get("/api/progresso", params={"save": nome}).json()
    assert p["cabecalho"]["percentual"] == 39.1
    assert p["cabecalho"]["missao"] == "Arcádia para Amadores"
    assert p["leitura"]["corpo"] == "desligado"
    assert all(i["concluido"] is None for c in p["categorias"] for g in c["grupos"] for i in g["itens"])


def test_amostra_com_corpo(tmp_path):
    nome = _amostra_atual()
    if not exportar.crypto.CHAVE_PADRAO.is_file():
        pytest.skip("sem chave em keys/")
    aj = servidor.Ajustes(saida=tmp_path / "progresso.json",
                          copiar=lambda c, d: {"copiado": False, "motivo": "sem_config", "arquivos": []})
    p = TestClient(servidor.criar_app(aj), base_url=LOCAL).get("/api/progresso", params={"save": nome}).json()
    exportar.validar(p)
    assert p["leitura"]["corpo"] == "lido"
    grupos = {g["id"]: g for c in p["categorias"] for g in c["grupos"]}
    assert grupos["esculturas_rupestres"]["concluidos"] == 10
    assert grupos["animais_lendarios"]["concluidos"] == 12
