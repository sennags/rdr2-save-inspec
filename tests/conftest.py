"""Fixtures comuns e a guarda da regra 1: a pasta de saves não muda durante a suíte."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from rdr2save.copiar_amostras import RAIZ_PROJETO, carregar_config

CONFIG_LOCAL = RAIZ_PROJETO / "config.local.toml"


def config_local():
    if not CONFIG_LOCAL.exists():
        return None
    cfg = carregar_config(CONFIG_LOCAL)
    return cfg if cfg.saves.is_dir() else None


def foto_da_pasta(pasta: Path) -> dict[str, tuple[int, int, str]]:
    """Nome -> (tamanho, mtime_ns, sha1) de todos os arquivos da pasta (só leitura)."""
    foto = {}
    for p in sorted(pasta.iterdir()):
        if p.is_file():
            st = p.stat()
            with open(p, "rb") as f:
                sha1 = hashlib.sha1(f.read()).hexdigest()
            foto[p.name] = (st.st_size, st.st_mtime_ns, sha1)
    return foto


@pytest.fixture(scope="session")
def cfg_local():
    cfg = config_local()
    if cfg is None:
        pytest.skip("config.local.toml ou pasta de saves ausente")
    return cfg


@pytest.fixture(scope="session")
def foto_inicial_saves():
    """Foto da pasta de saves tirada antes de qualquer teste (None se não houver)."""
    cfg = config_local()
    return foto_da_pasta(cfg.saves) if cfg else None


def foto_do_executavel(cfg) -> tuple[int, int] | None:
    """(tamanho, mtime_ns) do executável do jogo, sem lê-lo (None se não configurado)."""
    exe = getattr(cfg, "executavel", None) if cfg else None
    if exe is None or not exe.is_file():
        return None
    st = exe.stat()
    return (st.st_size, st.st_mtime_ns)


def pytest_sessionstart(session):
    cfg = config_local()
    session.config._foto_saves = foto_da_pasta(cfg.saves) if cfg else None
    session.config._foto_exe = foto_do_executavel(cfg)


def pytest_sessionfinish(session, exitstatus):
    cfg = config_local()
    antes_exe = getattr(session.config, "_foto_exe", None)
    if antes_exe is not None and foto_do_executavel(cfg) != antes_exe:
        print("\nREGRA 1 VIOLADA: o executável do jogo mudou (tamanho ou data) durante a suíte")
        session.exitstatus = 1
    antes = getattr(session.config, "_foto_saves", None)
    if antes is None:
        return
    depois = foto_da_pasta(cfg.saves)
    if antes != depois:
        mudados = sorted(set(antes) ^ set(depois) | {k for k in antes if antes.get(k) != depois.get(k)})
        print(f"\nREGRA 1 VIOLADA: a pasta de saves mudou durante a suíte: {mudados}")
        session.exitstatus = 1
