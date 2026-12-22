# Schema do `progresso.json` (etapa 6)

O `progresso.json` é gerado por `python -m rdr2save.exportar <save> -o progresso.json` e validado contra [`schema/progresso.schema.json`](../schema/progresso.schema.json) (JSON Schema 2020-12). O arquivo real fica fora do git (regras 2 e 5): ele traz o título completo, o SHA-1 e o progresso de um save.

**Regra central:** nenhum valor é preenchido por suposição. O que não foi lido do save é `null`. Um valor só sai preenchido quando vem de um campo marcado **CONFIRMADO** em [`campos.md`](campos.md); `tests/test_exportar.py` confere isso.

## De onde vêm os dados

| Parte | Fonte | Sem a fonte |
|---|---|---|
| `cabecalho` | título em texto plano do save (etapa 2) | sempre disponível |
| lista de itens de cada categoria | catálogo escrito à mão, `data/catalogo/*.json` (versionado) | — |
| estado de cada item, `geral.dinheiro_centavos` | corpo do save, descriptografado com a chave de `keys/` e lido pelo mapa dos campos `data/campos_pso.json` (versionado) | `null` |
| nomes exibidos | `data/i18n/pt-BR.json` (o JSON só guarda `id`) | — |

Os itens do catálogo são achados no save pelo **joaat do nome interno** (campo `chave` do catálogo, ex.: o nome do ícone de uma escultura no mapa). O catálogo não guarda hashes: o exportador os calcula. Os caminhos dos campos no esquema PSO (hashes) ficam em `data/campos_pso.json`, publicados por decisão de 2026-12-16.

## Estrutura

```text
{
  "versao_schema": 1,
  "fonte":      { arquivo, sha1, tamanho, data_arquivo, versao_parser, gerado_em },
  "cabecalho":  { titulo, autosave, missao, percentual, data },
  "leitura":    { corpo, campos_lidos: [ids de campos.md] },
  "geral":      { percentual, tempo_de_jogo, dinheiro_centavos, honra },
  "categorias": [ { id, ordem, total, concluidos, grupos: [ grupo ] } ]
}
grupo = { id, campo, lido, total, concluidos, minimo_100, [registros_no_save, registrados_no_save], itens: [ item ] }
item  = { id, concluido: true|false|null, medalha: "ouro"|"prata"|"bronze"|null, [conjunto] }
```

### `leitura.corpo`

| Valor | Significado |
|---|---|
| `lido` | chave conferida pelo bloco Z e mapa dos campos carregado; o corpo foi lido |
| `desligado` | exportação só do cabeçalho (`--so-cabecalho`) |
| `sem_chave` | não há chave em `keys/` |
| `sem_mapa_local` | o mapa dos campos (`data/campos_pso.json` ou o de `--campos`) não existe ou não tem nenhuma lista utilizável |
| `chave_nao_confere` | a chave não cifra o bloco de zeros deste save (outro build ou outro formato) |
| `formato_inesperado` | o texto plano não tem a estrutura RSAV/PSO esperada |

Em todos os casos diferentes de `lido`, todo `concluido` é `null`, `campos_lidos` é `[]` e o cabeçalho continua preenchido.

### Grupos e itens

- `campo`: o id da linha de `campos.md` que sustenta o grupo, ou `null` quando o grupo ainda não tem leitura.
- `lido`: `true` quando pelo menos um item (ou, no compêndio, a lista do save) foi lido.
- `total`: número de itens do catálogo; `null` quando o grupo ainda não tem catálogo (ex.: missões).
- `concluidos`: itens com `concluido: true`; `null` quando nada foi lido.
- `minimo_100`: quanto do grupo o jogo exige para o 100% (vem do catálogo, não do save). `0` = não conta para o 100%; `null` = conta, mas o número ainda não foi conferido (ex.: missões da história, pedidos de caça, plantas exóticas do Algernon). Nas cartas de cigarro o `12` é **um conjunto completo**, não 12 cartas quaisquer. Os números seguem checklists públicos de 100% (PowerPyx, GamesRadar) e ainda precisam ser conferidos no menu Progresso do jogo.
- `registros_no_save` / `registrados_no_save` (só no compêndio): tamanho da lista do save e quantos registros estão registrados, inclusive os itens que o catálogo ainda não nomeia. No compêndio o catálogo pode nomear menos itens que o `minimo_100`; a referência é a lista do save.
- `medalha`: só faz sentido em missões; até haver leitura, é sempre `null`.
- `conjunto` (só nas cartas de cigarro): id do conjunto, para agrupar na tela.

### Como cada fonte vira `concluido`

| Fonte no catálogo | `true` | `false` | `null` | Campo de `campos.md` |
|---|---|---|---|---|
| `inventario` | o item está no inventário com quantidade ≥ 1 | o inventário foi lido e o item não está nele | inventário não lido | `inventario_quantidade` + o do grupo (ex.: `cartas_de_cigarro`) |
| `icone_mapa` | o ícone está na lista de ativos | o ícone está na lista de inativos | o ícone não está em nenhuma das listas, ou elas não foram lidas | `icones_mapa` + o do grupo (`esculturas_rupestres`, `ossos_dinossauro`, `lendarios_mapa`) |
| `compendio` | o registro do item está ligado como registrado | o registro existe e não está registrado | o item não está na lista do save, ou ela não foi lida | o do grupo: cada lista do compêndio é um campo (`compendio_animais`, `compendio_plantas`, `compendio_cavalos`, `compendio_peixes`, `compendio_armas`, `compendio_equipamentos`) |

O marcador "estudado" do compêndio não é exportado: o significado dele ainda é HIPÓTESE em `campos.md`.

## Categorias (ordem da etapa 7)

| Categoria | Grupos com leitura | Grupos ainda sem leitura |
|---|---|---|
| `colecionaveis` | cartas de cigarro (144; 100%: 1 conjunto de 12), esculturas rupestres (10), ossos de dinossauro (30), apanhadores de sonhos (21 ícones; 100%: 20) | relíquias de família (não contam), plantas exóticas, túmulos (9), pontos de interesse (1), pedidos de caça, caça ao tesouro (1 cadeia) |
| `desafios` | — | 9 categorias × 10 etapas (catálogo pronto, estado `null`) |
| `compendio` | animais (98 nomeados de 178 registros; 100%: 50), plantas (43 de 43; 20), cavalos (19 de 19; 10), peixes (15 de 30; 10), armas (32 de 64; 48), equipamentos (5 de 79; 10) | gangues (6) |
| `lendarios` | animais lendários (16; 100%: 5) | peixes lendários (13; catálogo pronto, campo ainda HIPÓTESE) |
| `missoes`, `estranhos` | — | sem catálogo de itens (roadmap R2 e R5); estranhos: 10 linhas de missão |
| `eventos` | — | recompensas (5), encontros aleatórios (25), emboscada de gangue (1), esconderijos de gangues (6) |
| `jogador` | — | atributos no máximo (vida, vigor, Olho Morto), vínculo com o cavalo no nível 4 |
| `diversos` | — | cabanas (5), jogos de mesa (4), pregadores e agitadores (5), banho de hotel, show em Valentine, teatro em Saint Denis, receitas (6 tipos), roubos (4 tipos) |
| `acampamento` | — | melhorias do acampamento (não contam para o 100%) |

Os números entre parênteses na coluna da direita são o `minimo_100` do grupo.

## Compatibilidade

Mudanças que quebram o formato sobem `versao_schema`. Campos novos de leitura entram como grupos novos ou trocam um grupo de `fonte: null` para uma fonte, sem mudar o formato.
