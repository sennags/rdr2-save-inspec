"""Site local (etapa 7): checklist de 100% a partir do progresso.json.

Uso:
    python -m server.app [--porta 8000] [--so-cabecalho]
    uvicorn server.app:app --host 127.0.0.1

O servidor escuta só em 127.0.0.1 e só aceita requisições com Host local (protege contra
DNS rebinding). Rotas:

- GET  /api/saves        cópias da jogada atual (samples/atual/), com o cabeçalho de cada uma;
- GET  /api/progresso    progresso de um save (?save=<nome>; padrão: o mais recente);
- POST /api/recarregar   copia de novo os saves configurados (só leitura da pasta de saves,
                         via copiar_amostras), roda o exportador e devolve o JSON novo;
- GET  /api/i18n         textos da interface e nomes dos itens (data/i18n/pt-BR.json);
- /                      arquivos estáticos de web/.

Regra 1: o servidor nunca abre a pasta de saves. A cópia é feita por copiar_amostras (que só
lê a pasta de saves) e a gravação do progresso.json passa por exportar.gravar (validar_destino).
Só cópias de samples/atual/ são exportadas: as outras jogadas não aparecem no site (decisão 1).
"""

from __future__ import annotations

import argparse
import json
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from rdr2save import crypto, exportar, header
from rdr2save.copiar_amostras import RAIZ_PROJETO, carregar_config, copiar

HOST = "127.0.0.1"
HOSTS_LOCAIS = ["127.0.0.1", "localhost"]
PASTA_WEB = RAIZ_PROJETO / "web"
I18N_PADRAO = RAIZ_PROJETO / "data" / "i18n" / "pt-BR.json"
CONFIG_LOCAL = RAIZ_PROJETO / "config.local.toml"


def copiar_do_config(config: Path, destino: Path) -> dict:
    """Copia os slots configurados para destino (copiar_amostras: só lê a pasta de saves).

    "arquivos" lista só as cópias novas: um slot que não mudou não gera cópia.
    """
    if not config.is_file():
        return {"copiado": False, "motivo": "sem_config", "arquivos": []}

    def existentes() -> set[str]:
        return {p.relative_to(destino).as_posix() for p in destino.glob("*/*") if p.is_file()} if destino.is_dir() else set()

    antes = existentes()
    manifest = copiar(carregar_config(config), destino)
    novos = sorted(set(manifest["_copiados_agora"]) - antes)
    return {"copiado": True, "motivo": None, "arquivos": novos}


@dataclass
class Ajustes:
    """Pastas e arquivos que o servidor usa (os testes trocam por pastas temporárias)."""
    amostras: Path = RAIZ_PROJETO / "samples"
    grupo: str = "atual"
    saida: Path = exportar.SAIDA_PADRAO
    chave: Path | None = crypto.CHAVE_PADRAO
    campos: Path | None = exportar.CAMPOS_PADRAO
    i18n: Path = I18N_PADRAO
    config: Path = CONFIG_LOCAL
    copiar: Callable[[Path, Path], dict] = field(default=copiar_do_config)


def listar_saves(pasta: Path) -> list[dict]:
    """Cópias de saves da pasta (sem .bak), da mais recente à mais antiga, pelo cabeçalho."""
    saves = []
    if not pasta.is_dir():
        return saves
    for p in pasta.iterdir():
        if not p.is_file() or p.suffix == ".bak" or "_SRDR3" not in p.name:
            continue
        with open(p, "rb") as f:  # só o cabeçalho, só leitura
            dados = f.read(header.FIM_TITULO)
        try:
            cab = header.ler_cabecalho(dados)
        except header.CabecalhoInvalido:
            continue
        saves.append({"nome": p.name, "missao": cab.missao, "percentual": cab.percentual,
                      "autosave": cab.autosave, "data": cab.data, "titulo": cab.titulo})
    # mais recente primeiro: data do título; sem data, pelo nome (AAAA-MM-DD_...)
    return sorted(saves, key=lambda s: (s["data"] or "", s["nome"]), reverse=True)


def criar_app(aj: Ajustes | None = None) -> FastAPI:
    aj = aj or Ajustes()
    app = FastAPI(title="rdr2 save inspec", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=HOSTS_LOCAIS)
    trava = threading.Lock()
    cache: dict[str, dict] = {}

    def pasta() -> Path:
        return aj.amostras / aj.grupo

    def escolher(nome: str | None) -> Path:
        saves = listar_saves(pasta())
        if not saves:
            raise HTTPException(404, detail="nenhum save em samples/" + aj.grupo)
        if nome is None:
            return pasta() / saves[0]["nome"]
        if nome not in {s["nome"] for s in saves}:   # só nomes da lista: nada de caminhos
            raise HTTPException(404, detail="save desconhecido")
        return pasta() / nome

    def gerar(save: Path) -> dict:
        progresso = exportar.exportar(save, aj.chave, aj.campos)
        try:
            exportar.validar(progresso)
        except ImportError:
            pass  # jsonschema é só de desenvolvimento
        exportar.gravar(progresso, aj.saida)
        cache[save.name] = progresso
        return progresso

    @app.get("/api/saves")
    def api_saves() -> list[dict]:
        return listar_saves(pasta())

    @app.get("/api/progresso")
    def api_progresso(save: str | None = None) -> dict:
        with trava:
            alvo = escolher(save)
            return cache.get(alvo.name) or gerar(alvo)

    @app.post("/api/recarregar")
    def api_recarregar(save: str | None = None) -> dict:
        with trava:
            copia = aj.copiar(aj.config, aj.amostras)
            cache.clear()
            # depois de copiar, "sem save" significa o mais recente, que pode ser novo
            alvo = escolher(save if save in {s["nome"] for s in listar_saves(pasta())} else None)
            progresso = gerar(alvo)
            return {**progresso, "recarga": copia}

    @app.get("/api/i18n")
    def api_i18n() -> JSONResponse:
        with open(aj.i18n, "rb") as f:
            return JSONResponse(json.loads(f.read().decode("utf-8")))

    if PASTA_WEB.is_dir():
        app.mount("/", StaticFiles(directory=PASTA_WEB, html=True), name="web")
    return app


app = criar_app()


def main(argv: list[str] | None = None) -> int:
    import uvicorn
    ap = argparse.ArgumentParser(description="Site local do progresso (só em 127.0.0.1).")
    ap.add_argument("--porta", type=int, default=8000)
    ap.add_argument("--so-cabecalho", action="store_true", help="não lê o corpo: tudo além do cabeçalho fica null")
    args = ap.parse_args(argv)
    alvo = criar_app(Ajustes(chave=None, campos=None)) if args.so_cabecalho else "server.app:app"
    uvicorn.run(alvo, host=HOST, port=args.porta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
