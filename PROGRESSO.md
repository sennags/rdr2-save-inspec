# PROGRESSO — resumo final (2026-12-16)

Leitor local de progresso do RDR2 (modo história, PC/Steam, build `13773296`). As 7 etapas do MVP estão concluídas e publicadas em https://github.com/sennags/rdr2-save-inspec. Regras e convenções do projeto: [CLAUDE.md](CLAUDE.md). Fatos e hipóteses do formato: [docs/FORMATO.md](docs/FORMATO.md). Campos mapeados: [docs/campos.md](docs/campos.md).

O registro detalhado de cada sessão (comandos, saídas e decisões no momento em que foram tomadas) está no histórico do git: `git show 8a8bbc3:PROGRESSO.md`. O plano original está em `git show 8a8bbc3:PLANO.md`.

## O que funciona

| Peça | Módulo | O que faz |
|---|---|---|
| Cópia das amostras | `rdr2save/copiar_amostras.py` | copia os slots do `config.local.toml` para `samples/`, com SHA-1 conferido; `--listar` e `--slot` para os pares |
| Cabeçalho | `rdr2save/header.py` | título, autosave, missão, % e data/hora, sem chave |
| Análise sem chave | `rdr2save/analise.py` | entropia, blocos repetidos, checksum de `0x10C`, mapa de mudanças entre saves |
| Descriptografia | `rdr2save/crypto.py` | AES-256-ECB a partir de `0x110` com a chave de `keys/`; lê e confere o contêiner `RSAV` |
| Esquema PSO | `rdr2save/pso.py` | lê as 10 seções como campos tipados (caminho por hashes, tipo, offset, valor) |
| Diferenças | `rdr2save/diff.py` | compara pares de saves (descriptografado ou só cifrado), com repetição, controle e `--familia` |
| Exportador | `rdr2save/exportar.py` | gera o `progresso.json` (validado por `schema/progresso.schema.json`) a partir do catálogo e dos campos CONFIRMADOS |
| Site local | `server/app.py` + `web/` | checklist de 100% em http://127.0.0.1:8000, seletor de save e botão Recarregar |

Testes: `pytest` → **171 passed, 1 skipped** (o pulado é o teste com o executável real, que só roda com `RDR2_TESTAR_EXE=1`).

## O que o save realmente expõe

### Confirmado (lido e exportado)

Todos na seção `CODE`, achados pelo joaat do nome interno do item (detalhes e evidências em [docs/campos.md](docs/campos.md)):

| Campo | Como é lido | No save atual (`SRDR30015`) |
|---|---|---|
| Cabeçalho: missão, %, data, autosave | título UTF-16LE em texto plano | Arcádia para Amadores, 39,1% |
| Dinheiro | registro do inventário, `u64` em centavos (conferido com a tela do jogo) | lido |
| Inventário (quantidade por item) | lista de registros (id, quantidade) | lido |
| Cartas de cigarro | cada carta é um item `DOCUMENT_CIG_CARD_<CONJUNTO>_<N>` do inventário | 14/144 |
| Esculturas rupestres | ícone `MAP_*` na lista de ícones ativos do mapa | 10/10 |
| Ossos de dinossauro | idem (30 ícones) | 22/30 |
| Animais lendários | ícone "riscado" ativo no mapa | 12/16 |
| Compêndio de animais | lista de 178 registros `cmpndm_*` com 2 `bool`; exportado só o "registrado" | 59/98 nomeados (105/178 no save) |
| Compêndio: plantas, cavalos, peixes, armas, equipamentos | listas irmãs da de animais, 1 `bool` "registrado" cada (conferidas com o Compêndio do jogo em 2026-12-21) | plantas 22/43, cavalos 15/19, peixes 3/30, armas 28/64, equipamentos 27/79 (no save do dia 16) |
| Apanhadores de sonhos | ícone `MAP_COLLECTABLE_DREAMCATCHER_00`–`20` ativo no mapa | 1/21 |

### Hipóteses (não exportadas)

- O 1º `bool` do compêndio ser "estudado" (forte: nunca aparece ligado sem o 2º).
- Peixes lendários pelo ícone riscado no mapa (13 nomes; nenhum pescado, como no relato, mas falta um caso positivo). O catálogo já lista os 13, sem leitura.
- Túmulos pelos ícones `MAP_GRAVE_<nome>` (6 de 9 nomes) e gangues do compêndio (6 registros com contagens, sem `bool`).
- Os 15 últimos registros do compêndio de peixes serem os lendários (nenhum nome resolve).
- O `%` do título ser o do menu, e a missão do título ser a última concluída.
- Os 8 ossos inativos serem os do epílogo.
- Vender um conjunto de cartas tirar as cartas do inventário (o checklist as mostraria como não possuídas).
- Gastos acumulados na `S003`, contador de itens comprados e o 2º campo de "dinheiro" na lista de estatísticas.
- A `CODE` guardar o estado dos scripts e as seções `S` os dados estáveis; os bytes fora de campo serem endereços de memória.
- Significado dos tipos PSO 19, 31, 32 e 36, do `PSIG` e do hash do `CHKS` (os tamanhos estão confirmados).

### Ainda não mapeado

Desafios (catálogo pronto, estado `null`; ficam numa lista de estatísticas sem nomes conhecidos, exigem par), missões e medalhas, estranhos, relíquias, túmulos, peixes lendários, gangues, tempo de jogo, honra, roupas do caçador e melhorias do acampamento. Cada um exige um par de saves pelo [PROTOCOLO_DIFF.md](docs/PROTOCOLO_DIFF.md) ou uma lista de nomes internos.

## Limitações conhecidas

- **Chave por build:** a chave foi achada no `RDR2.exe` do build `13773296`. Uma atualização do jogo pode trocá-la; nesse caso o exportador devolve `chave_nao_confere` e mostra só o cabeçalho. A rotina que acha a chave (`rdr2save/localizar_chave.py`) existe **só localmente**, fora do repositório público: um clone precisa obter a chave por conta própria.
- **Idioma:** o parser do cabeçalho só conhece o título em PT-BR. Em outro idioma, os campos ficam `null` e o título bruto é preservado.
- **Nomes em PT-BR:** escritos por nós e ainda não conferidos com a grafia do jogo (`data/i18n/pt-BR.json`).
- **Compêndio:** 98 dos 178 animais têm nome no catálogo; o registro 166 (provavelmente o Tatanka) não resolve. Armas (32 de 64) e equipamentos (5 de 79) também só têm parte dos nomes: a contagem do grupo no site é a dos itens nomeados, e a linha "save: x/y registrados" mostra a da lista inteira.
- **Recarregar** só copia os slots listados no `config.local.toml`. Slots novos precisam entrar no config.
- O site mostra só `samples/atual/` (outras jogadas ficam de fora, por decisão) e não atualiza sozinho.
- O esquema da `CODE` varia entre saves (3 versões vistas). Os caminhos de `data/campos_pso.json` valem para as amostras atuais do build `13773296`.

## Como rodar do zero (Windows)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
copy config.example.toml config.local.toml    # ajuste a pasta de saves e o executável
git config core.hooksPath .githooks           # hook de privacidade
.venv\Scripts\python -m rdr2save.copiar_amostras
```

Sem chave, tudo além do cabeçalho fica `null`. Com a chave em `keys/rdr2_pc.key` (fora do git), o corpo é lido.

```powershell
# parser do cabeçalho
.venv\Scripts\python -m rdr2save.header samples\atual\<data>_SRDR30015
# exportador (grava progresso.json, fora do git; --so-cabecalho ignora o corpo)
.venv\Scripts\python -m rdr2save.exportar samples\atual\<data>_SRDR30015 -o progresso.json
# site local em http://127.0.0.1:8000 (--so-cabecalho e --porta opcionais)
.venv\Scripts\python -m server.app
# testes
.venv\Scripts\python -m pytest
```

## Decisões que continuam valendo

| Tema | Decisão |
|---|---|
| Amostras | jogada atual em `samples/atual/` (aparece no site); outras jogadas em `samples/outras/`, só para testes técnicos; pares do protocolo em `samples/pares/` |
| Executável | lido só em `"rb"`, só para achar a chave; nada dele vai para o repositório |
| Rotina da chave | fica só local (`.git/info/exclude`); publicar não tem volta |
| Caminhos dos campos | os que o exportador usa estão publicados em `data/campos_pso.json`; os de hipóteses e ruído ficam em `relatorios/campos.local.json` |
| Prioridade | colecionáveis, desafios, compêndio e lendários; honra e dinheiro sem prioridade |
| Idioma | catálogo por `id` estável; nomes em `data/i18n/<idioma>.json` |
| Stack do site | FastAPI + HTML/JS/CSS sem framework, só em `127.0.0.1` |

## Pistas para os grupos sem catálogo (2026-12-21)

Levantadas na sessão 3, no save do dia 16, e ainda não usadas. Os scripts que as geraram ficam só localmente em `relatorios/scripts_nomes/` (ignorado). Eles cruzam strings do trainer, lidas em `"rb"` só em memória, e nomes por padrão com o joaat de todos os valores do save. `detalhe.txt` traz a lista de ícones por prefixo e as listas do compêndio.

**Método que funcionou:** testar o joaat de nomes candidatos contra uma lista do save. Primeiro as strings do trainer; depois padrões como `MAP_<CATEGORIA>_<NN>` ou `cmpndm_<nome>`, com combinações de 1 a 3 palavras. É rápido: milhões de candidatos em menos de 1 minuto.

**Ícones do mapa com nome** (lista de ativos e de inativos). Dos 1.690 ícones, ~280 têm nome; os outros ~1.400 continuam sem nome.

| Prefixo | Ativos | Inativos | Grupo candidato do catálogo |
|---|---|---|---|
| `MAP_HIDEOUT_*` | 7 | 3 | `esconderijos_de_gangue` (o 100% pede 6) |
| `MAP_SHACK_*` e `MAP_SPECIAL_SHACK_*` | 6 | 23 | `cabanas` |
| `MAP_HOMESTEAD_*` | 11 | 2 | `pontos_de_interesse` |
| `MAP_LANDMARK_*` e `MAP_SPECIAL_LANDMARK_*` | 19 | 37 | `pontos_de_interesse` |
| `MAP_DISCOVERABLE_*` e `MAP_DISCOVERABLETEXT_*` | 7 | 57 | `pontos_de_interesse` |
| `MAP_SETTLEMENT_*`, `MAP_EVENTAREA_*` | 6 | 6 | — |
| `MAP_GRAVE_<nome>` (6 de 9 nomes) | 0 | 6 | `tumulos` (campo `tumulos`, HIPÓTESE) |

**Cuidado com o significado de "ativo":** nas esculturas, ossos e apanhadores, ativo quer dizer coletado. Num esconderijo ou numa cabana, pode querer dizer só "revelado no mapa", e não "limpo" ou "visitado". Antes de usar, confira com o jogador (como na sessão 3) ou faça um par de saves.

**O que não resolveu:**
- **desafios e estatísticas:** a lista de 2.682 estatísticas e as listas vizinhas são chaveadas por hash, sem nomes conhecidos. Precisam de par;
- **estranhos, missões, recompensas, encontros aleatórios, acampamento:** nenhuma lista óbvia apareceu. A seção `CODE` tem outras estruturas com nomes de missão e de personagens (cumprimentos do acampamento, ids de missão curtos), ainda não exploradas;
- **15 peixes lendários do compêndio, 32 armas, 74 equipamentos, 4 gangues e 80 animais:** ainda sem nome.

## Roadmap

- **Novos campos** (um par de saves cada): desafios, peixes lendários (confirmar no primeiro pescado), túmulos, gangues. Aparecem no site sem mudar a interface, só o catálogo e o exportador.
- **R2 — Inspetor de missões:** missões que faltam no capítulo, onde começam, pré-requisitos e as que já foram perdidas. Precisa do estado das missões no save e de um catálogo escrito à mão.
- **R3 — Tradução:** outro arquivo em `data/i18n/`.
- **R4 — Honra e dinheiro no site:** o dinheiro já é lido; a honra exige um par.
- **R1 (roupas do caçador) e R5 (melhorias do acampamento):** adiados até surgir uma fonte de nomes que dispense pares de saves.

## Histórico por etapa

| Etapa | Concluída | Resultado | Commits |
|---|---|---|---|
| 1 — Estrutura, `.gitignore`, cópia das amostras | 2026-12-16 | hook de privacidade, cópia auditável com SHA-1 | `17c20ee`, `d678c3e`, `f9b33fd` |
| 2 — Cabeçalho | 2026-12-16 | parser do título | `e7a25bd` |
| 3 — Análise estrutural | 2026-12-16 | checksum de `0x10C`, evidências de ECB | `75bf3ef` |
| 4 — Spike de descriptografia | 2026-12-16 | sucesso em 1 sessão: AES-256-ECB, sem compressão, contêiner `RSAV` + PSO | `ada74ca` |
| 5 — Mapeamento por diferença | 2026-12-16 | esquema PSO, diff, 2 sessões de pares, campos da tabela acima | `83eaacd`, `226de4f` |
| 6 — Exportador | 2026-12-16 | `progresso.json` com schema, catálogo e i18n | `8a8bbc3` |
| 7 — Site local | 2026-12-16 | FastAPI + web, Recarregar e seletor | `8a8bbc3` |
