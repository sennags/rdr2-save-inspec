"""Verificação de privacidade dos commits (regra 5 do CLAUDE.md).

Modos:
  --pre-commit        verifica os arquivos no índice (staged) e o e-mail do autor
  --commit-msg ARQ    verifica a mensagem de commit
  --todos             verifica todos os arquivos versionados (usado pelo pytest)

Os termos proibidos (nome do usuário do Windows, ID do perfil) são lidos de
config.local.toml em tempo de execução, então este script não os contém. Do mesmo
jeito, as chaves em keys/*.key são lidas na hora e procuradas em forma bruta, em hex
(com ou sem separadores) e em base64; a saída nunca mostra a chave.
Sai com código 1 e lista os problemas quando encontra algo.
"""

from __future__ import annotations

import argparse
import base64
import fnmatch
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PureWindowsPath

LIMITE_BINARIO = 100 * 1024
DOMINIO_NOREPLY = "@users.noreply.github.com"

PASTAS_PROIBIDAS = ("samples/", "keys/", "dumps/", "relatorios/", "capturas/")
EXCECOES = {"samples/LEIAME.md"}
EXTENSOES_PROIBIDAS = (".dll", ".exe", ".key", ".bin", ".bak")
EXTENSOES_IMAGEM = (
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico", ".tga", ".dds", ".tif", ".tiff",
)
NOMES_PROIBIDOS = (
    "SRDR3*", "PRDR3*", "cloudsavedata.dat", "Player", "ProfileSettings", "cfg.dat",
    "KeyMappings", "config.local.toml", "progresso.json", "manifest.json", "esperado.json",
)


# --- termos proibidos -------------------------------------------------------

def termos_da_config(caminho_config: Path) -> list[str]:
    """Deriva os termos proibidos do config.local.toml (usuário, ID do perfil, extras)."""
    if not caminho_config.exists():
        return []
    with open(caminho_config, "rb") as f:
        cfg = tomllib.load(f)
    termos: list[str] = []
    caminhos = cfg.get("caminhos", {})
    saves = caminhos.get("saves")
    if saves:
        partes = PureWindowsPath(saves).parts
        termos.append(partes[-1])  # ID do perfil
        baixas = [p.lower() for p in partes]
        if "users" in baixas:
            i = baixas.index("users")
            if i + 1 < len(partes):
                termos.append(partes[i + 1])  # nome do usuário do Windows
    exe = caminhos.get("executavel")
    if exe:
        # a pasta da biblioteca do jogo também identifica a máquina
        termos.append(str(PureWindowsPath(exe).parent))
    termos.extend(cfg.get("privacidade", {}).get("termos_extras", []))
    return [t for t in dict.fromkeys(termos) if t and len(t) >= 3]


def segredos_locais(raiz: Path) -> list[bytes]:
    """Chaves guardadas em keys/*.key (ignorado pelo git), para nunca serem versionadas."""
    pasta = raiz / "keys"
    if not pasta.is_dir():
        return []
    segredos = []
    for arq in sorted(pasta.glob("*.key")):
        with open(arq, "rb") as f:
            dados = f.read()
        if len(dados) >= 8:
            segredos.append(dados)
    return segredos


# --- regras -----------------------------------------------------------------

def _eh_binario(dados: bytes) -> bool:
    return b"\x00" in dados[:8192]


def verificar_arquivo(caminho: str, dados: bytes, termos: list[str],
                      segredos: list[bytes] = ()) -> list[str]:
    """Devolve a lista de problemas de um arquivo (caminho relativo, com '/')."""
    erros: list[str] = []
    nome = caminho.rsplit("/", 1)[-1]
    baixo = caminho.lower()

    if caminho not in EXCECOES:
        for pasta in PASTAS_PROIBIDAS:
            if baixo.startswith(pasta):
                erros.append(f"{caminho}: arquivos em {pasta} não podem ser versionados")
        if baixo.endswith(EXTENSOES_PROIBIDAS):
            erros.append(f"{caminho}: extensão proibida")
        if any(fnmatch.fnmatchcase(nome, p) for p in NOMES_PROIBIDOS):
            erros.append(f"{caminho}: nome de arquivo de save/configuração local")
        if baixo.endswith(EXTENSOES_IMAGEM) and not baixo.startswith("web/"):
            erros.append(f"{caminho}: imagem fora de web/")
        if _eh_binario(dados) and len(dados) > LIMITE_BINARIO:
            erros.append(f"{caminho}: binário acima de 100 KB ({len(dados)} bytes)")

    erros.extend(f"{caminho}: {m}" for m in procurar_termos(caminho, dados, termos))
    erros.extend(f"{caminho}: {m}" for m in procurar_segredos(dados, segredos))
    return erros


_NAO_HEX = re.compile(rb"0x|\\x|[^0-9a-f]")


def procurar_segredos(dados: bytes, segredos: list[bytes]) -> list[str]:
    """Procura cada chave em forma bruta, em base64 e em hex (ignorando separadores)."""
    if not segredos:
        return []
    so_hex = _NAO_HEX.sub(b"", dados.lower())
    achados = []
    for i, chave in enumerate(segredos, 1):
        if chave in dados or base64.b64encode(chave) in dados or chave.hex().encode() in so_hex:
            achados.append(f"contém a chave nº {i} de keys/ (a chave não é mostrada)")
    return achados


def procurar_termos(caminho: str, dados: bytes, termos: list[str]) -> list[str]:
    achados: list[str] = []
    texto = dados.decode("utf-8", errors="ignore").lower()
    texto16 = dados.decode("utf-16-le", errors="ignore").lower() if _eh_binario(dados) else ""
    for i, termo in enumerate(termos, 1):
        t = termo.lower()
        if t in caminho.lower() or t in texto or t in texto16:
            # não repete o termo na saída: só o número dele na lista
            achados.append(f"contém o termo proibido nº {i} de config.local.toml")
    return achados


def verificar_email(email: str) -> list[str]:
    if not email.strip().lower().endswith(DOMINIO_NOREPLY):
        return [f"e-mail do commit precisa ser o noreply do GitHub (*{DOMINIO_NOREPLY})"]
    return []


def verificar_mensagem(texto: str, termos: list[str], segredos: list[bytes] = ()) -> list[str]:
    dados = texto.encode("utf-8")
    return [f"mensagem de commit: {m}" for m in procurar_termos("", dados, termos) + procurar_segredos(dados, segredos)]


# --- integração com o git ---------------------------------------------------

def _git(*args: str, raiz: Path) -> bytes:
    return subprocess.run(["git", *args], cwd=raiz, check=True, capture_output=True).stdout


def _raiz() -> Path:
    saida = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], check=True, capture_output=True, text=True
    ).stdout.strip()
    return Path(saida)


def verificar_indice(raiz: Path, termos: list[str], segredos: list[bytes] = ()) -> list[str]:
    nomes = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z", raiz=raiz)
    erros: list[str] = []
    for nome in filter(None, nomes.decode("utf-8").split("\0")):
        dados = _git("show", f":{nome}", raiz=raiz)
        erros.extend(verificar_arquivo(nome, dados, termos, segredos))
    email = _git("config", "user.email", raiz=raiz).decode().strip()
    erros.extend(verificar_email(email))
    return erros


def verificar_todos(raiz: Path, termos: list[str], segredos: list[bytes] = ()) -> list[str]:
    nomes = _git("ls-files", "-z", raiz=raiz)
    erros: list[str] = []
    for nome in filter(None, nomes.decode("utf-8").split("\0")):
        caminho = raiz / nome
        dados = caminho.read_bytes() if caminho.exists() else b""
        erros.extend(verificar_arquivo(nome, dados, termos, segredos))
    return erros


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--pre-commit", action="store_true")
    g.add_argument("--commit-msg", metavar="ARQ")
    g.add_argument("--todos", action="store_true")
    args = p.parse_args(argv)

    raiz = _raiz()
    config = raiz / "config.local.toml"
    termos = termos_da_config(config)
    segredos = segredos_locais(raiz)
    if not termos:
        print("AVISO: config.local.toml ausente ou sem caminhos; termos pessoais não verificados.",
              file=sys.stderr)

    if args.pre_commit:
        erros = verificar_indice(raiz, termos, segredos)
    elif args.commit_msg:
        erros = verificar_mensagem(Path(args.commit_msg).read_text(encoding="utf-8"), termos, segredos)
    else:
        erros = verificar_todos(raiz, termos, segredos)

    if erros:
        print("Commit recusado pela verificação de privacidade (CLAUDE.md, regra 5):", file=sys.stderr)
        for e in erros:
            print(f"  - {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
