"""Regra 5: o hook de commit recusa arquivos e termos proibidos."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "tools" / "verificar_commit.py"

_spec = importlib.util.spec_from_file_location("verificar_commit", SCRIPT)
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)

PERFIL_FALSO = "ABCD1234"
USUARIO_FALSO = "fulanodetal"
EMAIL_OK = "1+teste@users.noreply.github.com"


# --- funções puras ----------------------------------------------------------

@pytest.mark.parametrize("caminho", [
    "samples/2026-12-10_SRDR30015", "samples/manifest.json", "keys/chave.txt", "dumps/x.txt",
    "relatorios/mapa.md", "lib/oo2core_9_win64.dll", "RDR2.exe", "docs/foto.png", "SRDR30000",
    "config.local.toml", "progresso.json",
])
def test_caminhos_proibidos(caminho):
    assert vc.verificar_arquivo(caminho, b"texto", [])


@pytest.mark.parametrize("caminho", ["samples/LEIAME.md", "web/icone.png", "docs/FORMATO.md", "rdr2save/x.py"])
def test_caminhos_permitidos(caminho):
    assert vc.verificar_arquivo(caminho, b"texto", []) == []


def test_binario_grande_e_recusado():
    assert vc.verificar_arquivo("data/x.dat", b"\x00" * (100 * 1024 + 1), [])
    assert vc.verificar_arquivo("data/x.dat", b"\x00" * 1000, []) == []


def test_termos_em_conteudo_caminho_e_utf16():
    termos = [PERFIL_FALSO]
    assert vc.verificar_arquivo("docs/a.md", f"perfil {PERFIL_FALSO.lower()}".encode(), termos)
    assert vc.verificar_arquivo(f"docs/{PERFIL_FALSO}.md", b"nada", termos)
    assert vc.verificar_arquivo("data/a.dat", b"\x00\x00" + PERFIL_FALSO.encode("utf-16-le"), termos)
    erros = vc.verificar_arquivo("docs/a.md", PERFIL_FALSO.encode(), termos)
    assert all(PERFIL_FALSO not in e for e in erros), "a saída não pode repetir o termo"


def test_chave_em_varias_formas_e_recusada():
    import base64
    chave = bytes(range(7, 39))
    formas = [
        chave,
        chave.hex().encode(),
        chave.hex().upper().encode(),
        chave.hex(" ").encode(),
        ", ".join(f"0x{b:02X}" for b in chave).encode(),
        "".join(f"\\x{b:02x}" for b in chave).encode(),
        base64.b64encode(chave),
        b"prefixo " + chave.hex()[:32].encode() + b"\n" + chave.hex()[32:].encode(),
    ]
    for forma in formas:
        erros = vc.verificar_arquivo("docs/a.md", b"texto " + forma + b" fim", [], [chave])
        assert erros, forma[:8]
        assert all(chave.hex() not in e.lower() for e in erros)
    assert vc.verificar_arquivo("docs/a.md", chave.hex()[:40].encode(), [], [chave]) == []
    assert vc.verificar_mensagem(f"chave {chave.hex()}", [], [chave])


def test_segredos_locais_le_keys(tmp_path):
    assert vc.segredos_locais(tmp_path) == []
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys" / "a.key").write_bytes(b"\x01" * 32)
    (tmp_path / "keys" / "a.json").write_text("{}")
    assert vc.segredos_locais(tmp_path) == [b"\x01" * 32]


def test_email():
    assert vc.verificar_email(EMAIL_OK) == []
    assert vc.verificar_email("alguem@outlook.com")


def test_termos_derivados_da_config(tmp_path):
    cfg = tmp_path / "config.local.toml"
    cfg.write_text(
        "[caminhos]\n"
        f"saves = 'C:\\Users\\{USUARIO_FALSO}\\Documents\\Rockstar Games\\Red Dead Redemption 2\\Profiles\\{PERFIL_FALSO}'\n"
        "executavel = 'X:\\Jogos\\RDR2\\RDR2.exe'\n"
        "[privacidade]\ntermos_extras = ['outroextra']\n",
        encoding="utf-8",
    )
    termos = vc.termos_da_config(cfg)
    assert {PERFIL_FALSO, USUARIO_FALSO, "outroextra", "X:\\Jogos\\RDR2"} <= set(termos)
    assert vc.termos_da_config(tmp_path / "nao_existe.toml") == []


# --- hook de verdade num repositório temporário -----------------------------

def _git(repo: Path, *args: str, check=True) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=check, env=env)


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "tools").mkdir(parents=True)
    (repo / "tools" / "verificar_commit.py").write_bytes(SCRIPT.read_bytes())
    py = Path(sys.executable).as_posix()
    hooks = repo / ".githooks"
    hooks.mkdir()
    (hooks / "pre-commit").write_text(
        f'#!/bin/sh\nexec "{py}" tools/verificar_commit.py --pre-commit\n', newline="\n")
    (hooks / "commit-msg").write_text(
        f'#!/bin/sh\nexec "{py}" tools/verificar_commit.py --commit-msg "$1"\n', newline="\n")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", EMAIL_OK)
    _git(repo, "config", "user.name", "teste")
    _git(repo, "config", "core.hooksPath", ".githooks")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / ".gitignore").write_text("config.local.toml\nsamples/*\n!samples/LEIAME.md\n")
    (repo / "config.local.toml").write_text(
        f"[caminhos]\nsaves = 'C:\\Users\\{USUARIO_FALSO}\\Docs\\Profiles\\{PERFIL_FALSO}'\n",
        encoding="utf-8")
    _git(repo, "add", ".")
    assert _git(repo, "commit", "-m", "inicial", check=False).returncode == 0
    return repo


def _tentar_commit(repo: Path, msg="teste") -> subprocess.CompletedProcess:
    return _git(repo, "commit", "-m", msg, check=False)


def test_hook_recusa_arquivo_em_samples(repo):
    (repo / "samples").mkdir()
    (repo / "samples" / "SRDR30015").write_bytes(b"\x00\x00\x00\x04save")
    _git(repo, "add", "-f", "samples/SRDR30015")
    r = _tentar_commit(repo)
    assert r.returncode != 0
    assert "samples/" in r.stderr


def test_hook_recusa_id_do_perfil_num_md(repo):
    (repo / "NOTAS.md").write_text(f"o perfil é {PERFIL_FALSO}\n", encoding="utf-8")
    _git(repo, "add", "NOTAS.md")
    r = _tentar_commit(repo)
    assert r.returncode != 0
    assert "termo proibido" in r.stderr
    assert PERFIL_FALSO not in r.stderr + r.stdout


def test_hook_recusa_usuario_na_mensagem(repo):
    (repo / "ok.md").write_text("conteúdo neutro\n", encoding="utf-8")
    _git(repo, "add", "ok.md")
    r = _tentar_commit(repo, msg=f"caminho de {USUARIO_FALSO}")
    assert r.returncode != 0


def test_hook_recusa_email_pessoal(repo):
    _git(repo, "config", "user.email", "alguem@outlook.com")
    (repo / "ok.md").write_text("conteúdo neutro\n", encoding="utf-8")
    _git(repo, "add", "ok.md")
    assert _tentar_commit(repo).returncode != 0


def test_hook_recusa_chave_de_keys(repo):
    chave = os.urandom(32)
    (repo / ".gitignore").write_text("config.local.toml\nsamples/*\n!samples/LEIAME.md\nkeys/\n")
    (repo / "keys").mkdir()
    (repo / "keys" / "rdr2_pc.key").write_bytes(chave)
    (repo / "notas.py").write_text(f"CHAVE = bytes.fromhex('{chave.hex()}')\n", encoding="utf-8")
    _git(repo, "add", ".gitignore", "notas.py")
    r = _tentar_commit(repo)
    assert r.returncode != 0
    assert "chave" in r.stderr
    assert chave.hex() not in (r.stderr + r.stdout).lower()


def test_hook_aceita_commit_limpo(repo):
    (repo / "samples").mkdir()
    (repo / "samples" / "LEIAME.md").write_text("build e datas\n", encoding="utf-8")
    (repo / "ok.md").write_text("conteúdo neutro\n", encoding="utf-8")
    _git(repo, "add", ".")
    r = _tentar_commit(repo)
    assert r.returncode == 0, r.stderr


# --- o próprio repositório --------------------------------------------------

def test_repositorio_atual_passa_na_verificacao():
    """Todos os arquivos versionados (inclusive CLAUDE.md e PROGRESSO.md) passam no filtro."""
    if not (RAIZ / "config.local.toml").exists():
        pytest.skip("config.local.toml ausente")
    r = subprocess.run([sys.executable, str(SCRIPT), "--todos"], cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_repositorio_usa_email_noreply_e_hook():
    email = subprocess.run(["git", "config", "user.email"], cwd=RAIZ, capture_output=True, text=True).stdout
    assert vc.verificar_email(email) == []
    caminho = subprocess.run(["git", "config", "core.hooksPath"], cwd=RAIZ, capture_output=True, text=True).stdout
    assert caminho.strip() == ".githooks"
