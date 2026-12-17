"""Regra 1: os saves originais são somente leitura."""

from __future__ import annotations

import ast
import builtins
import json
from pathlib import Path

import pytest

from rdr2save import copiar_amostras as ca
from rdr2save.copiar_amostras import Config, DestinoProibido, copiar, validar_destino

from conftest import foto_da_pasta

CABECALHO = b"\x00\x00\x00\x04" + "Missão Teste (10.0%) - 01/02/26".encode("utf-16-le") + b"\x00\x00"


def _saves_falsos(tmp_path: Path) -> Path:
    saves = tmp_path / "Documents" / "Profiles" / "PERFIL01"
    saves.mkdir(parents=True)
    for nome in ("SRDR30000", "SRDR30000.bak", "SRDR30003"):
        (saves / nome).write_bytes(CABECALHO.ljust(0x200, b"\x00") + nome.encode())
    return saves


# --- validação do destino ---------------------------------------------------

@pytest.mark.parametrize("sub", ["", "x", "x/y", "../OutroPerfil"])
def test_destino_dentro_de_profiles_e_recusado(tmp_path, sub):
    saves = _saves_falsos(tmp_path)
    with pytest.raises(DestinoProibido):
        validar_destino(saves / sub, saves)


def test_destino_com_pasta_profiles_em_outro_lugar_e_recusado(tmp_path):
    saves = _saves_falsos(tmp_path)
    with pytest.raises(DestinoProibido):
        validar_destino(tmp_path / "outro" / "profiles" / "samples", saves)


def test_copiar_com_destino_em_profiles_gera_erro_e_nao_escreve(tmp_path):
    saves = _saves_falsos(tmp_path)
    antes = foto_da_pasta(saves)
    cfg = Config(saves=saves, slots={"atual": ["SRDR30000"], "outras": []})
    with pytest.raises(DestinoProibido):
        copiar(cfg, saves / "samples")
    assert foto_da_pasta(saves) == antes
    assert not (saves / "samples").exists()


def test_cli_recusa_destino_em_profiles(tmp_path):
    saves = _saves_falsos(tmp_path)
    config = tmp_path / "config.toml"
    config.write_text(f"[caminhos]\nsaves = '{saves}'\n[amostras]\natual = ['SRDR30000']\n", encoding="utf-8")
    assert ca.main(["--config", str(config), "--destino", str(saves.parent / "samples")]) == 3
    assert not (saves.parent / "samples").exists()


@pytest.mark.parametrize("sub", ["", "x", "x/y.bin"])
def test_destino_na_pasta_do_jogo_e_recusado(tmp_path, sub):
    saves = _saves_falsos(tmp_path)
    jogo = tmp_path / "Jogos" / "Red Dead Redemption 2"
    with pytest.raises(DestinoProibido):
        validar_destino(jogo / sub, saves, proibidas=[jogo])
    assert validar_destino(tmp_path / "keys", saves, proibidas=[jogo]) == (tmp_path / "keys").resolve()


def test_protecoes_locais_incluem_a_pasta_do_jogo(cfg_local):
    saves, proibidas = ca.protecoes_locais()
    assert saves == cfg_local.saves
    if cfg_local.executavel is None:
        pytest.skip("config.local.toml sem [caminhos] executavel")
    assert cfg_local.executavel.parent in proibidas
    with pytest.raises(DestinoProibido):
        validar_destino(cfg_local.executavel.parent / "keys", saves, proibidas)


def test_pasta_de_saves_real_e_recusada_como_destino(cfg_local):
    # só valida o caminho (função pura); nada é escrito
    with pytest.raises(DestinoProibido):
        validar_destino(cfg_local.saves / "samples", cfg_local.saves)


# --- cópia: só leitura na origem --------------------------------------------

def test_copia_so_abre_a_origem_em_rb(tmp_path, monkeypatch):
    saves = _saves_falsos(tmp_path)
    antes = foto_da_pasta(saves)
    aberturas = []
    open_original = builtins.open

    def espiao(arquivo, mode="r", *a, **k):
        aberturas.append((Path(arquivo).resolve(), mode))
        return open_original(arquivo, mode, *a, **k)

    monkeypatch.setattr(builtins, "open", espiao)
    cfg = Config(saves=saves, slots={"atual": ["SRDR30000"], "outras": ["SRDR30003", "SRDR39999"]})
    destino = tmp_path / "samples"
    copiar(cfg, destino)
    monkeypatch.undo()

    em_saves = [(p, m) for p, m in aberturas if saves.resolve() in p.parents]
    assert em_saves, "a cópia deveria ler os saves"
    assert all(m == "rb" for _, m in em_saves), em_saves
    assert all(destino.resolve() in p.parents for p, m in aberturas if m != "rb")
    assert foto_da_pasta(saves) == antes

    manifest = json.loads((destino / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["arquivos"]) == {
        f"atual/{p.name}" for p in (destino / "atual").iterdir()
    } | {f"outras/{p.name}" for p in (destino / "outras").iterdir()}
    for chave, info in manifest["arquivos"].items():
        copia = destino / chave
        original = saves / info["origem"]
        assert ca.sha1_arquivo(copia) == ca.sha1_arquivo(original) == info["sha1"]
        assert copia.stat().st_mtime_ns == original.stat().st_mtime_ns
        assert copia.name == f"{info['data_arquivo']}_{info['origem']}"
    esperado = json.loads((destino / "esperado.json").read_text(encoding="utf-8"))
    assert esperado["atual/" + next(iter((destino / "atual").iterdir())).name]["titulo"] == (
        "Missão Teste (10.0%) - 01/02/26"
    )


def test_copia_repetida_nao_duplica_nem_sobrescreve(tmp_path):
    saves = _saves_falsos(tmp_path)
    cfg = Config(saves=saves, slots={"atual": ["SRDR30000"], "outras": []})
    destino = tmp_path / "samples"
    copiar(cfg, destino)
    copiar(cfg, destino)
    assert len(list((destino / "atual").iterdir())) == 2

    # o slot muda de conteúdo no mesmo dia: a cópia antiga é preservada
    original = saves / "SRDR30000"
    st = original.stat()
    original.write_bytes(original.read_bytes() + b"novo")
    import os
    os.utime(original, ns=(st.st_atime_ns, st.st_mtime_ns))
    copiar(cfg, destino)
    assert len(list((destino / "atual").iterdir())) == 3


def test_copia_real_nao_altera_a_pasta_de_saves(cfg_local, foto_inicial_saves, tmp_path):
    copiar(cfg_local, tmp_path / "samples")
    assert foto_da_pasta(cfg_local.saves) == foto_inicial_saves


# --- verificação estática ---------------------------------------------------

MODOS_ESCRITA = set("wax+")


def _chamadas_de_escrita(arquivo: Path):
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    for no in ast.walk(arvore):
        if not isinstance(no, ast.Call):
            continue
        nome = getattr(no.func, "id", None) or getattr(no.func, "attr", None)
        if nome == "open":
            modo = no.args[1] if len(no.args) > 1 else next(
                (k.value for k in no.keywords if k.arg == "mode"), None)
            if isinstance(modo, ast.Constant) and MODOS_ESCRITA & set(modo.value):
                yield no.lineno
            elif modo is not None and not isinstance(modo, ast.Constant):
                yield no.lineno  # modo dinâmico: tratar como escrita
        elif nome in {"write_bytes", "write_text", "copy", "copy2", "copyfile", "move",
                      "replace", "rename", "unlink", "rmtree", "remove", "utime"}:
            yield no.lineno


def test_escrita_so_em_funcoes_protegidas_por_validar_destino():
    """Todo ponto de escrita do pacote e do servidor fica numa função que chama validar_destino."""
    pacote = Path(ca.__file__).parent
    for arquivo in [*pacote.glob("*.py"), *(pacote.parent / "server").glob("*.py")]:
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        funcoes = [n for n in ast.walk(arvore) if isinstance(n, ast.FunctionDef)]
        for linha in _chamadas_de_escrita(arquivo):
            dona = [f for f in funcoes if f.lineno <= linha <= f.end_lineno]
            assert dona, f"{arquivo.name}:{linha} escreve fora de função"
            corpo = ast.unparse(dona[-1])
            assert "validar_destino(" in corpo, f"{arquivo.name}:{linha} escreve sem validar_destino"


# --- etapa 5: --listar e --slot (pares do protocolo de diferenças) -------------

def _config_falsa(tmp_path: Path, saves: Path) -> Path:
    cfg = tmp_path / "config.local.toml"
    cfg.write_text(f"[caminhos]\nsaves = '{saves}'\n\n[amostras]\natual = []\noutras = []\n", encoding="utf-8")
    return cfg


def test_listar_so_le_e_nao_copia(tmp_path, monkeypatch, capsys):
    saves = _saves_falsos(tmp_path)
    antes = foto_da_pasta(saves)
    modos = []
    open_original = builtins.open

    def espiao(arquivo, mode="r", *a, **k):
        if saves.resolve() in Path(arquivo).resolve().parents:
            modos.append(mode)
        return open_original(arquivo, mode, *a, **k)

    monkeypatch.setattr(builtins, "open", espiao)
    destino = tmp_path / "samples"
    assert ca.main(["--config", str(_config_falsa(tmp_path, saves)), "--destino", str(destino), "--listar"]) == 0
    monkeypatch.undo()
    saida = capsys.readouterr().out
    assert "SRDR30000" in saida and "SRDR30003" in saida and ".bak" not in saida
    assert "Missão Teste (10.0%)" in saida
    assert set(modos) == {"rb"}
    assert not destino.exists()
    assert foto_da_pasta(saves) == antes


def test_slot_avulso_vai_para_pares(tmp_path, capsys):
    saves = _saves_falsos(tmp_path)
    antes = foto_da_pasta(saves)
    destino = tmp_path / "samples"
    rc = ca.main(["--config", str(_config_falsa(tmp_path, saves)), "--destino", str(destino),
                  "--slot", "SRDR30000", "SRDR30003"])
    assert rc == 0
    copias = sorted(p.name.split("_", 1)[1] for p in (destino / "pares").iterdir())
    assert copias == ["SRDR30000", "SRDR30000.bak", "SRDR30003"]
    assert not any(any((destino / g).iterdir()) for g in ("atual", "outras"))
    manifest = json.loads((destino / "manifest.json").read_text(encoding="utf-8"))
    assert {i["grupo"] for i in manifest["arquivos"].values()} == {"pares"}
    assert foto_da_pasta(saves) == antes


def test_slot_avulso_com_destino_em_profiles_e_recusado(tmp_path):
    saves = _saves_falsos(tmp_path)
    rc = ca.main(["--config", str(_config_falsa(tmp_path, saves)), "--destino", str(saves / "samples"),
                  "--slot", "SRDR30000"])
    assert rc == 3
    assert not (saves / "samples").exists()
