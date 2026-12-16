"""Copia os saves configurados para samples/, sem nunca escrever na pasta de saves.

Uso:
    python -m rdr2save.copiar_amostras [--config config.local.toml] [--destino samples]
    python -m rdr2save.copiar_amostras --listar
    python -m rdr2save.copiar_amostras --slot SRDR30005 SRDR30006 --grupo pares

- Lê a pasta de saves em config.local.toml ([caminhos] saves) e os slots em [amostras].
- Cada slot é copiado com o .bak, quando existir, para samples/atual/ ou samples/outras/.
- O nome da cópia é AAAA-MM-DD_<nome>, com a data de modificação do original.
- Preserva a data do arquivo, confere o SHA-1 da cópia com o do original e registra
  tamanho e SHA-1 em samples/manifest.json.
- Recusa qualquer destino dentro de uma pasta Profiles ou da pasta de saves (regra 1).
- --listar só mostra os slots da pasta de saves (data, hora, tamanho e título), sem copiar.
  Serve para saber qual arquivo cada save do protocolo da etapa 5 criou.
- --slot copia os slots dados para o grupo de --grupo (padrão: pares), sem mexer no config.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
GRUPOS = ("atual", "outras", "pares")   # pares: saves do protocolo de diferenças (etapa 5)
TAM_TITULO = 0x100  # região em texto plano usada só para registrar o título bruto


class DestinoProibido(Exception):
    """O destino de escrita aponta para a pasta de saves do jogo."""


@dataclass
class Config:
    saves: Path
    slots: dict[str, list[str]]
    executavel: Path | None = None


def carregar_config(caminho: Path) -> Config:
    with open(caminho, "rb") as f:
        cfg = tomllib.load(f)
    saves = Path(cfg["caminhos"]["saves"])
    exe = cfg["caminhos"].get("executavel")
    amostras = cfg.get("amostras", {})
    slots = {g: list(amostras.get(g, [])) for g in GRUPOS}
    return Config(saves=saves, slots=slots, executavel=Path(exe) if exe else None)


def protecoes_locais(config: Path = RAIZ_PROJETO / "config.local.toml") -> tuple[Path, tuple[Path, ...]]:
    """(pasta de saves, outras pastas protegidas) para usar em validar_destino.

    A pasta do jogo (a do executável) também é protegida. Sem config.local.toml não há
    pasta de saves conhecida; validar_destino ainda recusa qualquer pasta Profiles.
    """
    if not config.exists():
        return RAIZ_PROJETO / "__sem_pasta_de_saves__", ()
    cfg = carregar_config(config)
    return cfg.saves, ((cfg.executavel.parent,) if cfg.executavel else ())


def validar_destino(destino: Path, saves: Path, proibidas: Iterable[Path] = ()) -> Path:
    """Garante que `destino` não está dentro de Profiles, da pasta de saves nem de
    nenhuma pasta de `proibidas` (ex.: a pasta do jogo).

    Devolve o destino resolvido. Levanta DestinoProibido caso contrário.
    """
    destino_r = destino.resolve()
    saves_r = saves.resolve()
    if any(p.lower() == "profiles" for p in destino_r.parts):
        raise DestinoProibido(f"destino dentro de uma pasta Profiles: {destino_r}")
    if destino_r == saves_r or saves_r in destino_r.parents:
        raise DestinoProibido(f"destino dentro da pasta de saves: {destino_r}")
    if saves_r.parent.name.lower() == "profiles":
        profiles = saves_r.parent
        if destino_r == profiles or profiles in destino_r.parents:
            raise DestinoProibido(f"destino dentro de Profiles: {destino_r}")
    for pasta in proibidas:
        pasta_r = Path(pasta).resolve()
        if destino_r == pasta_r or pasta_r in destino_r.parents:
            raise DestinoProibido(f"destino dentro de uma pasta protegida (ex.: pasta do jogo): {destino_r}")
    return destino_r


def sha1_arquivo(caminho: Path) -> str:
    h = hashlib.sha1()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def titulo_bruto(dados: bytes) -> str | None:
    """Título UTF-16LE a partir de 0x04 (só para o esperado.json; o parser é a etapa 2)."""
    if dados[:4] != b"\x00\x00\x00\x04":
        return None
    regiao = dados[4:TAM_TITULO]
    fim = next((i for i in range(0, len(regiao) - 1, 2) if regiao[i:i + 2] == b"\x00\x00"), len(regiao))
    return regiao[:fim].decode("utf-16-le", errors="replace")


def _arquivos_do_slot(saves: Path, slot: str) -> list[Path]:
    return [p for p in (saves / slot, saves / f"{slot}.bak") if p.is_file()]


def _nome_copia(origem: Path, mtime: float) -> str:
    data = dt.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d")
    return f"{data}_{origem.name}"


def _copiar_um(origem: Path, pasta_destino: Path, saves: Path) -> dict:
    st = origem.stat()
    with open(origem, "rb") as f:  # regra 1: a pasta de saves só é aberta em "rb"
        dados = f.read()
    sha1 = hashlib.sha1(dados).hexdigest()

    nome = _nome_copia(origem, st.st_mtime)
    destino = pasta_destino / nome
    n = 2
    while destino.exists() and sha1_arquivo(destino) != sha1:
        destino = pasta_destino / f"{nome}_{n}"  # não sobrescreve uma amostra diferente
        n += 1

    destino = validar_destino(destino, saves)
    if not destino.exists():
        with open(destino, "xb") as f:
            f.write(dados)
        os.utime(destino, ns=(st.st_atime_ns, st.st_mtime_ns))

    sha1_copia = sha1_arquivo(destino)
    if sha1_copia != sha1:
        raise RuntimeError(f"SHA-1 da cópia difere do original: {destino}")

    return {
        "origem": origem.name,
        "copia": destino.name,
        "tamanho": st.st_size,
        "sha1": sha1,
        "data_arquivo": dt.datetime.fromtimestamp(st.st_mtime).date().isoformat(),
        "titulo": titulo_bruto(dados),
    }


def _gravar_json(caminho: Path, obj: dict, saves: Path) -> None:
    caminho = validar_destino(caminho, saves)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def copiar(config: Config, destino: Path) -> dict:
    """Copia os slots configurados para `destino` e devolve o manifest."""
    destino = validar_destino(destino, config.saves)
    if not config.saves.is_dir():
        raise FileNotFoundError(f"pasta de saves não encontrada: {config.saves}")

    manifest_path = destino / "manifest.json"
    esperado_path = destino / "esperado.json"
    destino.mkdir(parents=True, exist_ok=True)
    manifest = {"arquivos": {}}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    esperado = json.loads(esperado_path.read_text(encoding="utf-8")) if esperado_path.exists() else {}

    novos = []
    for grupo in GRUPOS:
        pasta = validar_destino(destino / grupo, config.saves)
        pasta.mkdir(exist_ok=True)
        for slot in config.slots.get(grupo, []):
            arquivos = _arquivos_do_slot(config.saves, slot)
            if not arquivos:
                print(f"AVISO: slot {slot} não existe na pasta de saves", file=sys.stderr)
            for origem in arquivos:
                info = _copiar_um(origem, pasta, config.saves)
                chave = f"{grupo}/{info['copia']}"
                titulo = info.pop("titulo")
                info["grupo"] = grupo
                manifest["arquivos"][chave] = info
                # valores esperados dos testes: só acrescenta, nunca reescreve
                esperado.setdefault(chave, {"sha1": info["sha1"], "titulo": titulo})
                novos.append(chave)

    manifest["gerado_em"] = dt.datetime.now().isoformat(timespec="seconds")
    _gravar_json(manifest_path, manifest, config.saves)
    _gravar_json(esperado_path, esperado, config.saves)
    manifest["_copiados_agora"] = novos
    return manifest


def listar_slots(saves: Path) -> list[dict]:
    """Slots SRDR3* da pasta de saves (sem os .bak), do mais antigo ao mais novo. Só leitura."""
    slots = []
    for p in saves.iterdir():
        if not (p.is_file() and p.name.startswith("SRDR3") and p.suffix != ".bak"):
            continue
        with open(p, "rb") as f:  # regra 1: só leitura, e só o cabeçalho
            cabecalho = f.read(TAM_TITULO)
        st = p.stat()
        slots.append({"slot": p.name, "mtime": st.st_mtime, "tamanho": st.st_size,
                      "titulo": titulo_bruto(cabecalho)})
    return sorted(slots, key=lambda s: s["mtime"])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Copia os saves configurados para samples/ (somente leitura).")
    p.add_argument("--config", type=Path, default=RAIZ_PROJETO / "config.local.toml")
    p.add_argument("--destino", type=Path, default=RAIZ_PROJETO / "samples")
    p.add_argument("--listar", action="store_true", help="só lista os slots da pasta de saves")
    p.add_argument("--slot", nargs="+", metavar="SRDR3....", help="copia só estes slots")
    p.add_argument("--grupo", choices=GRUPOS, default="pares", help="grupo dos slots de --slot (padrão: pares)")
    args = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if not args.config.exists():
        print(f"config não encontrada: {args.config} (copie config.example.toml)", file=sys.stderr)
        return 2
    config = carregar_config(args.config)
    if args.listar:
        for s in listar_slots(config.saves):
            quando = dt.datetime.fromtimestamp(s["mtime"]).strftime("%Y-%m-%d %H:%M:%S")
            print(f"{s['slot']:12} {quando}  {s['tamanho']:>9}  {s['titulo']}")
        return 0
    if args.slot:
        config = Config(saves=config.saves, slots={args.grupo: list(args.slot)}, executavel=config.executavel)
    try:
        manifest = copiar(config, args.destino)
    except DestinoProibido as e:
        print(f"RECUSADO: {e}", file=sys.stderr)
        return 3

    for chave in manifest["_copiados_agora"]:
        a = manifest["arquivos"][chave]
        print(f"{chave:40} {a['tamanho']:>9}  {a['sha1']}")
    print(f"{len(manifest['_copiados_agora'])} arquivos; manifest em {args.destino / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
