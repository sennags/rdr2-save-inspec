"""Compara pares de saves para achar o campo que uma ação do jogo altera (etapa 5).

Uso:
    python -m rdr2save.diff A B [--repeticao C D]... [--controle E F]... [--delta N] [--familia]
                                [--max 50] [--saida relatorios/] [--cifrado]

- A e B são cópias em samples/ (nunca os originais): A antes da ação, B logo depois.
- --repeticao C D: outro par com a mesma ação. O sinal precisa aparecer em todos os pares.
- --controle E F: par salvo sem ação nenhuma. Tudo o que muda nele é ruído e é descontado
  (tempo de jogo, posição, relógio do jogo...).
- --familia: as repetições casam pelo campo sem os índices de array. Use quando cada
  repetição mexe num registro diferente de uma lista (ex.: 2 animais do compêndio).
- --delta N: marca os campos numéricos que mudaram exatamente N (ex.: -100 para gastar $1).

Dois modos:
- descriptografado (padrão, exige a chave em keys/): compara campo a campo, pelo caminho
  no esquema PSO (rdr2save.pso), e mostra tipo, antes, depois e delta. Bytes que mudam
  fora de qualquer campo conhecido também aparecem, com a posição no bloco.
- cifrado (--cifrado, ou sem chave): só lista as regiões de 16 bytes que mudaram. Localiza,
  mas não lê valores.

O resumo vai para a saída padrão. A lista completa vai para relatorios/ (ignorado pelo git,
regra 5), em Markdown e JSON. Os saves são abertos só em "rb".
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from rdr2save import analise, crypto, pso
from rdr2save.copiar_amostras import RAIZ_PROJETO, protecoes_locais, validar_destino

PASTA_RELATORIOS = RAIZ_PROJETO / "relatorios"
TIPOS_INTEIROS = {"bool", "s8", "u8", "s16", "u16", "s32", "u32", "u64", "s64", "enum", "flags"}


# --- leitura ---------------------------------------------------------------------------

@dataclass
class SecaoLida:
    nome: str
    pso: pso.Pso
    campos: dict[str, pso.Campo]
    cobertos: bytearray


def ler_secoes(tp: bytes) -> dict[str, SecaoLida]:
    """Todas as seções do texto plano, com os campos indexados pelo caminho."""
    secoes = {}
    for s in crypto.ler_rsav(tp).secoes:
        p = pso.ler_pso(tp, s)
        lt = pso.campos(p)
        secoes[s.nome] = SecaoLida(s.nome, p, {c.caminho: c for c in lt.campos}, lt.cobertos)
    return secoes


def ler_save(caminho: Path, chave: bytes) -> bytes:
    with open(caminho, "rb") as f:   # regra 1: só leitura
        dados = f.read()
    if not crypto.chave_valida(chave, dados):
        raise crypto.FormatoInesperado(f"{caminho.name}: a chave não confere pelo bloco Z")
    return crypto.descriptografar(dados, chave)


# --- comparação descriptografada -----------------------------------------------------------

@dataclass
class Mudanca:
    chave: str          # identifica a mudança entre pares: caminho do campo, ou posição do byte
    tipo: str
    antes: object
    depois: object
    offset_a: int | None = None
    offset_b: int | None = None
    dica: str = ""

    @property
    def delta(self) -> float | None:
        if isinstance(self.antes, (int, float)) and isinstance(self.depois, (int, float)) \
                and not isinstance(self.antes, bool):
            d = self.depois - self.antes
            return round(d, 6) if isinstance(d, float) else d
        return None


def _dica(tipo: str, antes: object, depois: object) -> str:
    """Pista legível: contador +1, liga/desliga, bits que mudaram."""
    if antes is None:
        return "novo"
    if depois is None:
        return "removido"
    if tipo in TIPOS_INTEIROS and isinstance(antes, int) and isinstance(depois, int):
        partes = []
        d = depois - antes
        if d in (1, -1):
            partes.append(f"contador {d:+d}")
        if {antes, depois} == {0, 1}:
            partes.append("liga" if depois else "desliga")
        elif antes >= 0 and depois >= 0 and tipo not in ("bool",):
            x = antes ^ depois
            if x and bin(x).count("1") <= 4:
                ligados = [i for i in range(64) if x >> i & 1 and depois >> i & 1]
                desligados = [i for i in range(64) if x >> i & 1 and antes >> i & 1]
                if ligados:
                    partes.append("liga bit " + ",".join(map(str, ligados)))
                if desligados:
                    partes.append("desliga bit " + ",".join(map(str, desligados)))
        return "; ".join(partes)
    return ""


def _faixas(indices: list[int]) -> list[tuple[int, int]]:
    faixas: list[tuple[int, int]] = []
    for i in indices:
        if faixas and i == faixas[-1][1]:
            faixas[-1] = (faixas[-1][0], i + 1)
        else:
            faixas.append((i, i + 1))
    return faixas


@dataclass
class DiffSecao:
    nome: str
    mudancas: list[Mudanca] = field(default_factory=list)
    campos_a: int = 0
    campos_b: int = 0
    psin_mesmo_tamanho: bool = True


def comparar_secoes(a: dict[str, SecaoLida], b: dict[str, SecaoLida]) -> dict[str, DiffSecao]:
    """Diferenças campo a campo, seção a seção, entre dois textos planos já lidos."""
    saida = {}
    for nome in sorted(set(a) | set(b), key=lambda n: (n != "CODE", n)):
        d = DiffSecao(nome)
        saida[nome] = d
        sa, sb = a.get(nome), b.get(nome)
        if sa is None or sb is None:
            d.mudancas.append(Mudanca(f"{nome}:*", "secao", "presente" if sa else None,
                                      "presente" if sb else None, dica="seção só em um dos saves"))
            continue
        d.campos_a, d.campos_b = len(sa.campos), len(sb.campos)
        for caminho in sa.campos.keys() | sb.campos.keys():
            ca, cb = sa.campos.get(caminho), sb.campos.get(caminho)
            va = ca.valor if ca else None
            vb = cb.valor if cb else None
            if ca and cb and va == vb:
                continue
            tipo = (ca or cb).tipo
            d.mudancas.append(Mudanca(caminho, tipo, va, vb, ca.offset if ca else None,
                                      cb.offset if cb else None, _dica(tipo, va, vb)))
        # bytes fora de qualquer campo (preenchimento, cabeçalhos de estrutura, tipos sem leitura)
        pa, pb = sa.pso.psin, sb.pso.psin
        d.psin_mesmo_tamanho = len(pa) == len(pb)
        if d.psin_mesmo_tamanho:
            soltos = [i for i in range(len(pa)) if pa[i] != pb[i] and not sa.cobertos[i] and not sb.cobertos[i]]
            for ini, fim in _faixas(soltos):
                onde = pso.localizar(sa.pso, sa.pso.base + ini)
                d.mudancas.append(Mudanca(f"{onde}#{fim - ini}", "bytes", pa[ini:fim].hex(), pb[ini:fim].hex(),
                                          sa.pso.base + ini, sb.pso.base + ini, "fora de campo"))
        d.mudancas.sort(key=lambda m: (m.offset_a if m.offset_a is not None else m.offset_b or 0))
    return saida


# --- modo cifrado ------------------------------------------------------------------------

def comparar_cifrado(a: bytes, b: bytes) -> dict[str, DiffSecao]:
    """Só as regiões (blocos de 16 bytes) que mudam. Exige saves do mesmo tamanho."""
    d = DiffSecao("cifrado")
    if len(a) != len(b):
        d.psin_mesmo_tamanho = False
        d.mudancas.append(Mudanca("cifrado:*", "tamanho", len(a), len(b), dica="tamanhos diferentes"))
        return {"cifrado": d}
    n = analise.BLOCO
    for o in range(0, len(a), n):
        if a[o:o + n] != b[o:o + n]:
            d.mudancas.append(Mudanca(f"bloco@0x{o:x}", "bloco16", None, None, o, o, "bloco cifrado mudou"))
    return {"cifrado": d}


# --- vários pares --------------------------------------------------------------------------

@dataclass
class Resultado:
    modo: str
    principal: dict[str, DiffSecao]
    sinal: list[Mudanca]
    em_todas_as_repeticoes: int
    descartadas_pelo_controle: int
    pares: list[str]
    soltos_fora: int = 0       # mudanças de bytes fora de campo deixadas fora do sinal
    repeticoes: int = 0


def familia(chave: str) -> str:
    """O caminho sem os índices de array: "a.b[3].c" -> "a.b[].c"."""
    return re.sub(r"\[\d+\]", "[]", chave)


def chaves(diff: dict[str, DiffSecao], por_familia: bool = False) -> set[str]:
    return {familia(m.chave) if por_familia else m.chave for d in diff.values() for m in d.mudancas}


def cruzar(principal: dict[str, DiffSecao], repeticoes: list[dict[str, DiffSecao]],
           controles: list[dict[str, DiffSecao]], soltos: bool = False,
           por_familia: bool = False) -> tuple[list[Mudanca], int, int]:
    """Sinal = mudanças do par principal que também mudam em todas as repetições e em nenhum
    controle. Devolve (sinal, quantas sobreviveram às repetições, quantas o controle tirou).

    Bytes fora de campo (tipo "bytes") só entram com soltos=True: quase sempre são
    preenchimento com lixo de memória, que muda a cada save.

    Com por_familia=True, as repetições casam pelo caminho sem os índices de array: serve
    para listas com um registro por item (compêndio, inventário), em que cada repetição
    mexe num registro diferente. O controle continua casando pelo caminho exato."""
    todas = [m for d in principal.values() for m in d.mudancas if soltos or m.tipo != "bytes"]
    if repeticoes:
        reps = [chaves(r, por_familia) for r in repeticoes]
        chave_de = familia if por_familia else (lambda k: k)
        comuns = [m for m in todas if all(chave_de(m.chave) in r for r in reps)]
    else:
        comuns = todas
    ruido = set().union(*(chaves(c) for c in controles)) if controles else set()
    sinal = [m for m in comuns if m.chave not in ruido]
    return sinal, len(comuns), len(comuns) - len(sinal)


def analisar(pares: list[tuple[Path, Path]], controles: list[tuple[Path, Path]],
             cifrado: bool = False, chave: bytes | None = None, soltos: bool = False,
             por_familia: bool = False) -> Resultado:
    """pares[0] é o par principal; os outros são repetições da mesma ação."""
    if not cifrado and chave is None:
        chave = crypto.carregar_chave()
    cache: dict[Path, object] = {}

    def lido(p: Path):
        if p not in cache:
            if cifrado:
                with open(p, "rb") as f:   # regra 1: só leitura
                    cache[p] = f.read()
            else:
                cache[p] = ler_secoes(ler_save(p, chave))
        return cache[p]

    def comparar_par(a: Path, b: Path) -> dict[str, DiffSecao]:
        return comparar_cifrado(lido(a), lido(b)) if cifrado else comparar_secoes(lido(a), lido(b))

    diffs = [comparar_par(a, b) for a, b in pares]
    ctrl = [comparar_par(a, b) for a, b in controles]
    sinal, comuns, descartadas = cruzar(diffs[0], diffs[1:], ctrl, soltos, por_familia)
    nomes = [f"{a.name} x {b.name}" for a, b in pares] + [f"controle: {a.name} x {b.name}" for a, b in controles]
    fora = 0 if soltos else sum(m.tipo == "bytes" for d in diffs[0].values() for m in d.mudancas)
    return Resultado("cifrado" if cifrado else "descriptografado", diffs[0], sinal, comuns, descartadas,
                     nomes, fora, len(pares) - 1)


# --- saída -----------------------------------------------------------------------------------

def _fmt(v: object) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:g}"
    if isinstance(v, list):
        return "(" + ", ".join(_fmt(x) for x in v) + ")"
    s = str(v)
    return s if len(s) <= 40 else s[:37] + "..."


def linha(m: Mudanca, delta_alvo: float | None = None) -> str:
    d = m.delta
    extra = f" Δ={_fmt(d)}" if d is not None else ""
    if delta_alvo is not None and d is not None and abs(d - delta_alvo) < 1e-6:
        extra += "  <== delta procurado"
    dica = f"  [{m.dica}]" if m.dica else ""
    return f"{m.chave}  {m.tipo}  {_fmt(m.antes)} -> {_fmt(m.depois)}{extra}{dica}"


def resumo_texto(r: Resultado, maximo: int = 50, delta_alvo: float | None = None) -> str:
    out = [f"modo: {r.modo}", "pares: " + "; ".join(r.pares), ""]
    out.append("par principal, por seção (campos mudados / campos em A / B):")
    for d in r.principal.values():
        aviso = "" if d.psin_mesmo_tamanho else "  (PSIN de tamanhos diferentes: bytes fora de campo não comparados)"
        out.append(f"  {d.nome}: {len(d.mudancas)} / {d.campos_a} / {d.campos_b}{aviso}")
    total = sum(len(d.mudancas) for d in r.principal.values())
    out.append("")
    out.append(f"mudanças no par principal: {total}")
    if r.soltos_fora:
        out.append(f"  das quais {r.soltos_fora} são bytes fora de campo, deixados fora do sinal (use --soltos)")
    if r.repeticoes:
        out.append(f"presentes também nas {r.repeticoes} repetição(ões): {r.em_todas_as_repeticoes}")
    if any(p.startswith("controle:") for p in r.pares):
        out.append(f"descartadas pelo controle: {r.descartadas_pelo_controle}")
    out.append(f"SINAL: {len(r.sinal)}")
    sinal = r.sinal
    if delta_alvo is not None:
        sinal = sorted(sinal, key=lambda m: not (m.delta is not None and abs(m.delta - delta_alvo) < 1e-6))
    for m in sinal[:maximo]:
        out.append("  " + linha(m, delta_alvo))
    if len(sinal) > maximo:
        out.append(f"  ... mais {len(sinal) - maximo} (lista completa em relatorios/)")
    return "\n".join(out) + "\n"


def relatorio_md(r: Resultado, delta_alvo: float | None = None) -> str:
    texto = ["# Diff de saves (etapa 5)", "", "Gerado por `python -m rdr2save.diff`. Contém valores do save:",
             "fica em `relatorios/`, ignorado pelo git (regra 5).", "", "```", resumo_texto(r, 10**9, delta_alvo), "```"]
    return "\n".join(texto) + "\n"


def relatorio_json(r: Resultado) -> str:
    def m2d(m: Mudanca) -> dict:
        x = asdict(m)
        x["delta"] = m.delta
        return x
    return json.dumps({"modo": r.modo, "pares": r.pares, "sinal": [m2d(m) for m in r.sinal],
                       "secoes": {n: {"mudancas": len(d.mudancas), "campos_a": d.campos_a, "campos_b": d.campos_b}
                                  for n, d in r.principal.items()}},
                      ensure_ascii=False, indent=1)


def gravar(pasta: Path, nome: str, conteudo: str) -> Path:
    """Grava em `pasta` (relatorios/). Recusa a pasta de saves, Profiles e a pasta do jogo."""
    saves, proibidas = protecoes_locais()
    pasta_r = validar_destino(pasta, saves, proibidas)
    pasta_r.mkdir(parents=True, exist_ok=True)
    destino = validar_destino(pasta_r / nome, saves, proibidas)
    with open(destino, "w", encoding="utf-8", newline="\n") as f:
        f.write(conteudo)
    return destino


# --- CLI -----------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("a", type=Path, help="save antes da ação (cópia em samples/)")
    ap.add_argument("b", type=Path, help="save logo depois da ação")
    ap.add_argument("--repeticao", nargs=2, type=Path, action="append", default=[], metavar=("C", "D"))
    ap.add_argument("--controle", nargs=2, type=Path, action="append", default=[], metavar=("E", "F"))
    ap.add_argument("--delta", type=float, help="delta numérico procurado (ex.: -100)")
    ap.add_argument("--max", type=int, default=50, help="máximo de linhas de sinal na tela")
    ap.add_argument("--saida", type=Path, default=PASTA_RELATORIOS, help="pasta dos relatórios")
    ap.add_argument("--cifrado", action="store_true", help="não descriptografa: só blocos que mudam")
    ap.add_argument("--soltos", action="store_true", help="inclui no sinal os bytes fora de campo")
    ap.add_argument("--familia", action="store_true",
                    help="repetições casam pelo campo sem os índices de array (um registro por item)")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    cifrado = args.cifrado
    if not cifrado and not crypto.CHAVE_PADRAO.is_file():
        print("aviso: sem chave em keys/; usando o modo cifrado", file=sys.stderr)
        cifrado = True
    pares = [(args.a, args.b)] + [tuple(p) for p in args.repeticao]
    try:
        r = analisar(pares, [tuple(p) for p in args.controle], cifrado=cifrado, soltos=args.soltos,
                     por_familia=args.familia)
    except (crypto.FormatoInesperado, crypto.ChaveInvalida, pso.PsoInvalido) as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 4
    print(resumo_texto(r, args.max, args.delta), end="")
    base = f"diff5_{args.a.name}_x_{args.b.name}"
    md = gravar(args.saida, base + ".md", relatorio_md(r, args.delta))
    gravar(args.saida, base + ".json", relatorio_json(r))
    print(f"relatório: {md.relative_to(RAIZ_PROJETO).as_posix() if md.is_relative_to(RAIZ_PROJETO) else md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
