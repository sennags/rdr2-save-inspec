"""Exportador do progresso.json (etapa 6).

Uso:
    python -m rdr2save.exportar <save> [-o progresso.json] [--chave keys/rdr2_pc.key]
                                [--campos data/campos_pso.json] [--so-cabecalho]

Gera um JSON estável com tudo o que foi lido do save, sem inventar nada:

- o cabeçalho (etapa 2) sempre;
- os campos do corpo só quando há chave (keys/, fora do git) e o mapa dos campos
  (data/campos_pso.json, versionado). Sem um dos dois, todo valor do corpo fica null;
- a lista de itens de cada categoria vem do catálogo escrito à mão (data/catalogo/). O save
  só preenche o estado. Um item sem leitura fica com "concluido": null.

Os itens do catálogo são achados no save pelo joaat do nome interno (campo "chave" do
catálogo). O catálogo não tem hashes: eles são calculados aqui. Os caminhos dos campos no
esquema PSO (hashes) estão em data/campos_pso.json, publicados por decisão de 2026-12-16.

Só preenche campos marcados CONFIRMADO em docs/campos.md (tests/test_exportar.py confere).
O save é aberto só em "rb", e a saída passa por validar_destino (regra 1).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from rdr2save import analise, crypto, header, pso
from rdr2save.copiar_amostras import RAIZ_PROJETO, protecoes_locais, validar_destino

VERSAO_SCHEMA = 1
PASTA_CATALOGO = RAIZ_PROJETO / "data" / "catalogo"
SCHEMA = RAIZ_PROJETO / "schema" / "progresso.schema.json"
CAMPOS_PADRAO = RAIZ_PROJETO / "data" / "campos_pso.json"
SAIDA_PADRAO = RAIZ_PROJETO / "progresso.json"

# campo de docs/campos.md que sustenta cada valor do corpo
CAMPO_DINHEIRO = "dinheiro_inventario"
FONTES = ("inventario", "icone_mapa", "compendio")
CAMPO_DA_FONTE = {   # campo de campos.md que a leitura de cada fonte usa, além do campo do grupo
    "inventario": "inventario_quantidade",
    "icone_mapa": "icones_mapa",
    "compendio": None,   # cada lista do compêndio é o próprio campo do grupo (compendio_animais, ...)
}


def joaat(nome: str) -> int:
    """Hash Jenkins one-at-a-time do nome interno, sem distinguir maiúsculas (FORMATO.md)."""
    return analise._joaat_finalizar(analise._joaat_atualizar(0, nome.lower().encode("ascii")))


def versao_parser() -> str:
    try:
        return version("rdr2save")
    except PackageNotFoundError:
        return "0+local"


# --- mapa local dos campos ------------------------------------------------------------

@dataclass(frozen=True)
class Lista:
    """Uma lista da seção: prefixo do caminho até o array e os membros usados de cada registro."""
    secao: str
    prefixo: str              # caminho até o nome do array, sem "[...]"
    membros: dict[str, str]   # papel ("id", "valor", "registrado") -> hash do membro em hex ("" = o próprio elemento)


@dataclass
class MapaLocal:
    inventario: Lista | None = None
    id_dinheiro: int | None = None
    compendios: dict[str, Lista] = field(default_factory=dict)   # campo (compendio_*) -> lista
    icones_ativos: Lista | None = None
    icones_inativos: Lista | None = None

    @property
    def vazio(self) -> bool:
        return not (self.inventario or self.compendios or self.icones_ativos)

    def listas(self) -> list[Lista]:
        return [x for x in (self.inventario, *self.compendios.values(), self.icones_ativos, self.icones_inativos) if x]


def _lista(caminho: str, membros: dict[str, str]) -> Lista:
    secao, _, resto = caminho.partition(":")
    return Lista(secao, f"{secao}:{resto.split('[]')[0]}", membros)


def carregar_mapa_local(caminho: Path = CAMPOS_PADRAO) -> MapaLocal:
    """Lê o mapa dos campos. Entradas ausentes ou incompletas ficam None."""
    mapa = MapaLocal()
    if not caminho.is_file():
        return mapa
    with open(caminho, "rb") as f:
        campos = json.loads(f.read().decode("utf-8")).get("campos", {})
    inv = campos.get("inventario_quantidade") or {}
    if {"lista", "id_membro", "valor"} <= inv.keys():
        mapa.inventario = _lista(inv["lista"], {"id": inv["id_membro"], "valor": inv["valor"]})
    din = campos.get(CAMPO_DINHEIRO) or {}
    if mapa.inventario and "id_valor" in din:
        mapa.id_dinheiro = int(din["id_valor"], 16)
    for nome, comp in campos.items():
        if not nome.startswith("compendio_") or not isinstance(comp, dict):
            continue
        registrado = [h for h, s in (comp.get("flags_significado") or {}).items() if s.startswith("registrado")]
        if {"lista", "id_membro"} <= comp.keys() and len(registrado) == 1:
            mapa.compendios[nome] = _lista(comp["lista"], {"id": comp["id_membro"], "registrado": registrado[0]})
    ic = campos.get("icones_mapa") or {}
    if {"ativos", "inativos"} <= ic.keys():
        mapa.icones_ativos = _lista(ic["ativos"], {"id": ""})
        mapa.icones_inativos = _lista(ic["inativos"], {"id": ""})
    return mapa


# --- leitura do corpo ---------------------------------------------------------------------

@dataclass
class Leitura:
    """Estado lido do corpo do save. None = não lido."""
    inventario: dict[int, int] | None = None     # id do item -> quantidade
    dinheiro: int | None = None                  # centavos
    compendios: dict[str, dict[int, bool]] = field(default_factory=dict)   # campo -> {id do item -> registrado}
    icones_ativos: set[int] | None = None
    icones_inativos: set[int] | None = None


def _como_hash(v: object) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and re.fullmatch(r"[0-9a-fA-F]{8}", v):
        return int(v, 16)
    return None


def registros(campos: dict[str, pso.Campo], lista: Lista) -> dict[int, dict[str, object]]:
    """Registros da lista: índice -> {papel: valor}. Aceita `P[k]`, `P[k].m` e `P[k]>tipo.m`."""
    papel_de = {m: p for p, m in lista.membros.items()}
    rx = re.compile(re.escape(lista.prefixo) + r"\[(\d+)\](?:>[0-9a-f]{8})?(?:\.([0-9a-f]{8}))?$")
    saida: dict[int, dict[str, object]] = {}
    for caminho, c in campos.items():
        if not caminho.startswith(lista.prefixo + "["):
            continue
        m = rx.match(caminho)
        if not m:
            continue
        papel = papel_de.get(m.group(2) or "")
        if papel:
            saida.setdefault(int(m.group(1)), {})[papel] = c.valor
    return saida


def ler_corpo(campos_por_secao: dict[str, dict[str, pso.Campo]], mapa: MapaLocal) -> Leitura:
    lt = Leitura()
    if mapa.inventario:
        inv: dict[int, int] = {}
        for r in registros(campos_por_secao.get(mapa.inventario.secao, {}), mapa.inventario).values():
            h, q = _como_hash(r.get("id")), r.get("valor")
            if h is not None and isinstance(q, int) and not isinstance(q, bool):
                inv[h] = inv.get(h, 0) + q
        if inv:
            lt.inventario = inv
            if mapa.id_dinheiro is not None and mapa.id_dinheiro in inv:
                lt.dinheiro = inv[mapa.id_dinheiro]
    for nome, lista in mapa.compendios.items():
        comp: dict[int, bool] = {}
        for r in registros(campos_por_secao.get(lista.secao, {}), lista).values():
            h, reg = _como_hash(r.get("id")), r.get("registrado")
            if h is not None and isinstance(reg, int):
                comp[h] = bool(reg)
        if comp:
            lt.compendios[nome] = comp
    if mapa.icones_ativos and mapa.icones_inativos:
        conj = []
        for lista in (mapa.icones_ativos, mapa.icones_inativos):
            regs = registros(campos_por_secao.get(lista.secao, {}), lista).values()
            conj.append({h for r in regs if (h := _como_hash(r.get("id"))) is not None})
        if conj[0] or conj[1]:
            lt.icones_ativos, lt.icones_inativos = conj
    return lt


def ler_campos_do_texto_plano(tp: bytes, secoes: set[str]) -> dict[str, dict[str, pso.Campo]]:
    saida = {}
    for s in crypto.ler_rsav(tp).secoes:
        if s.nome in secoes:
            saida[s.nome] = {c.caminho: c for c in pso.campos(pso.ler_pso(tp, s)).campos}
    return saida


# --- catálogo ------------------------------------------------------------------------------

def carregar_catalogo(pasta: Path = PASTA_CATALOGO) -> list[dict]:
    cats = []
    for p in sorted(pasta.glob("*.json")):
        with open(p, "rb") as f:
            cats.append(json.loads(f.read().decode("utf-8")))
    return sorted(cats, key=lambda c: (c["ordem"], c["categoria"]))


def _estado_item(fonte: str | None, campo: str | None, chave: str | None, lt: Leitura | None) -> bool | None:
    if lt is None or fonte is None or not chave:
        return None
    h = joaat(chave)
    if fonte == "inventario":
        return None if lt.inventario is None else lt.inventario.get(h, 0) >= 1
    if fonte == "icone_mapa":
        if lt.icones_ativos is None:
            return None
        if h in lt.icones_ativos:
            return True
        return False if h in lt.icones_inativos else None
    if fonte == "compendio":
        comp = lt.compendios.get(campo or "")
        return None if comp is None else comp.get(h)
    raise ValueError(f"fonte desconhecida no catálogo: {fonte}")


def _contar(itens: list[dict]) -> tuple[int | None, int | None]:
    if not itens:
        return None, None
    lidos = [i["concluido"] for i in itens if i["concluido"] is not None]
    return len(itens), (sum(lidos) if lidos else None)


def montar(cab: header.Cabecalho, fonte: dict, catalogo: list[dict], lt: Leitura | None,
           estado_corpo: str) -> dict:
    """Junta cabeçalho, catálogo e leitura num dict no formato de schema/progresso.schema.json."""
    campos_lidos: set[str] = set()
    categorias = []
    for cat in catalogo:
        grupos = []
        for g in cat["grupos"]:
            itens = []
            for it in g["itens"]:
                item = {"id": it["id"], "concluido": _estado_item(g["fonte"], g["campo"], it.get("chave"), lt), "medalha": None}
                if "conjunto" in it:
                    item["conjunto"] = it["conjunto"]
                itens.append(item)
            lido = any(i["concluido"] is not None for i in itens)
            total, concluidos = _contar(itens)
            grupo = {"id": g["id"], "campo": g["campo"], "lido": lido, "total": total,
                     "concluidos": concluidos, "minimo_100": g["minimo_100"], "itens": itens}
            if g["fonte"] == "compendio":
                comp = lt.compendios.get(g["campo"]) if lt else None
                grupo["registros_no_save"] = len(comp) if comp else None
                grupo["registrados_no_save"] = sum(comp.values()) if comp else None
                lido = lido or comp is not None
                grupo["lido"] = lido
            if lido:
                campos_lidos.update(c for c in (g["campo"], CAMPO_DA_FONTE[g["fonte"]]) if c)
            grupos.append(grupo)
        com_total = [g for g in grupos if g["total"] is not None]
        com_leitura = [g for g in com_total if g["concluidos"] is not None]
        categorias.append({
            "id": cat["categoria"], "ordem": cat["ordem"],
            "total": sum(g["total"] for g in com_total) if com_total else None,
            "concluidos": sum(g["concluidos"] for g in com_leitura) if com_leitura else None,
            "grupos": grupos,
        })
    dinheiro = lt.dinheiro if lt else None
    if dinheiro is not None:
        campos_lidos.update({CAMPO_DINHEIRO, CAMPO_DA_FONTE["inventario"]})
    return {
        "versao_schema": VERSAO_SCHEMA,
        "fonte": fonte,
        "cabecalho": asdict(cab),
        "leitura": {"corpo": estado_corpo, "campos_lidos": sorted(campos_lidos)},
        "geral": {"percentual": cab.percentual, "tempo_de_jogo": None,
                  "dinheiro_centavos": dinheiro, "honra": None},
        "categorias": categorias,
    }


# --- exportação ---------------------------------------------------------------------------

def _fonte(caminho: Path, dados: bytes) -> dict:
    return {
        "arquivo": caminho.name,
        "sha1": hashlib.sha1(dados).hexdigest(),
        "tamanho": len(dados),
        "data_arquivo": dt.datetime.fromtimestamp(caminho.stat().st_mtime).isoformat(timespec="seconds"),
        "versao_parser": versao_parser(),
        "gerado_em": dt.datetime.now().isoformat(timespec="seconds"),
    }


def ler_estado(dados: bytes, chave: Path | None, campos_local: Path | None) -> tuple[Leitura | None, str]:
    """(leitura, estado do corpo). Sem chave ou sem mapa local, a leitura é None."""
    if chave is None or campos_local is None:
        return None, "desligado"
    try:
        k = crypto.carregar_chave(chave)
    except (crypto.ChaveAusente, crypto.ChaveInvalida):
        return None, "sem_chave"
    mapa = carregar_mapa_local(campos_local)
    if mapa.vazio:
        return None, "sem_mapa_local"
    if not crypto.chave_valida(k, dados):
        return None, "chave_nao_confere"
    secoes = {x.secao for x in mapa.listas()}
    try:
        campos = ler_campos_do_texto_plano(crypto.descriptografar(dados, k), secoes)
    except (crypto.FormatoInesperado, pso.PsoInvalido):
        return None, "formato_inesperado"
    return ler_corpo(campos, mapa), "lido"


def exportar(save: Path, chave: Path | None = crypto.CHAVE_PADRAO, campos_local: Path | None = CAMPOS_PADRAO,
             catalogo: list[dict] | None = None) -> dict:
    with open(save, "rb") as f:  # regra 1: só leitura
        dados = f.read()
    cab = header.ler_cabecalho(dados)
    lt, estado = ler_estado(dados, chave, campos_local)
    return montar(cab, _fonte(save, dados), carregar_catalogo() if catalogo is None else catalogo, lt, estado)


def validar(progresso: dict) -> None:
    """Valida contra schema/progresso.schema.json (precisa do pacote jsonschema, extra dev)."""
    import jsonschema
    with open(SCHEMA, "rb") as f:
        jsonschema.validate(progresso, json.loads(f.read().decode("utf-8")))


def gravar(progresso: dict, destino: Path) -> Path:
    saves, proibidas = protecoes_locais()
    destino = validar_destino(destino, saves, proibidas)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(validar_destino(destino, saves, proibidas), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(progresso, ensure_ascii=False, indent=2) + "\n")
    return destino


def resumo(progresso: dict) -> str:
    """Resumo para a tela: só contagens e o cabeçalho, sem valores do corpo além delas."""
    cab = progresso["cabecalho"]
    linhas = [f"save: {progresso['fonte']['arquivo']}",
              f"cabeçalho: {cab['missao']} ({cab['percentual']}%), autosave={cab['autosave']}",
              f"corpo: {progresso['leitura']['corpo']}; campos lidos: {', '.join(progresso['leitura']['campos_lidos']) or '-'}"]
    for c in progresso["categorias"]:
        for g in c["grupos"]:
            if g["total"] is None and not g["lido"]:
                estado = "sem catálogo, não lido"
            elif not g["lido"]:
                estado = f"não lido ({g['total']} no catálogo)"
            else:
                estado = f"{g['concluidos']}/{g['total']}"
                if "registros_no_save" in g and g["registros_no_save"] is not None:
                    estado += f" (save: {g['registrados_no_save']}/{g['registros_no_save']} registrados)"
            linhas.append(f"  {c['id']}/{g['id']}: {estado}")
    return "\n".join(linhas)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("save", type=Path, help="cópia de um save (ex.: samples/atual/...SRDR30015)")
    ap.add_argument("-o", "--saida", type=Path, default=SAIDA_PADRAO, help="arquivo de saída (padrão: progresso.json)")
    ap.add_argument("--chave", type=Path, default=crypto.CHAVE_PADRAO)
    ap.add_argument("--campos", type=Path, default=CAMPOS_PADRAO, help="mapa dos campos (padrão: data/campos_pso.json)")
    ap.add_argument("--so-cabecalho", action="store_true", help="não lê o corpo: tudo além do cabeçalho fica null")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if args.so_cabecalho:
            progresso = exportar(args.save, None, None)
        else:
            progresso = exportar(args.save, args.chave, args.campos)
    except header.CabecalhoInvalido as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2
    try:
        validar(progresso)
    except ImportError:
        print("aviso: pacote jsonschema ausente; o JSON não foi validado contra o schema", file=sys.stderr)
    destino = gravar(progresso, args.saida)
    print(resumo(progresso))
    print(f"gravado: {destino.relative_to(RAIZ_PROJETO).as_posix() if destino.is_relative_to(RAIZ_PROJETO) else destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
