# PROGRESSO

Registro do andamento das etapas do [PLANO.md](PLANO.md). Uma entrada por sessão de trabalho: data, etapa, o que foi feito, evidência (comando ou teste) e próximo passo.

| Etapa | Status | Última atualização |
|---|---|---|
| 1 — Estrutura, `.gitignore` e cópia das amostras | concluída | 2026-12-16 |
| 2 — Parser do cabeçalho | concluída | 2026-12-16 |
| 3 — Análise estrutural | concluída | 2026-12-16 |
| 4 — Spike de descriptografia | concluída (sucesso) | 2026-12-16 |
| 5 — Mapeamento por diferença | concluída (dinheiro, inventário, compêndio, cartas de cigarro, lendários, esculturas e ossos; roupas e acampamento adiados) | 2026-12-16 |
| 6 — Exportador | concluída | 2026-12-16 |
| 7 — Site local | concluída | 2026-12-16 |

## Registro

### 2026-12-16 — Etapa 7: site local

**O que foi feito**

- **`server/app.py`** (FastAPI): `python -m server.app [--porta 8000] [--so-cabecalho]` ou `uvicorn server.app:app --host 127.0.0.1`.
  - Escuta só em `127.0.0.1`. Um `TrustedHostMiddleware` recusa (400) qualquer Host que não seja `127.0.0.1` ou `localhost`, o que também protege contra DNS rebinding. As páginas de documentação automática do FastAPI estão desligadas.
  - Rotas: `GET /api/saves` (cópias de `samples/atual/`, sem `.bak`, da mais recente à mais antiga, pelo cabeçalho), `GET /api/progresso?save=<nome>` (padrão: a mais recente), `POST /api/recarregar` e `GET /api/i18n`. Os arquivos de `web/` são servidos em `/`.
  - `?save=` só aceita um nome da lista: caminhos, `.bak` e saves de `samples/outras/` dão 404 (decisão 1: outras jogadas não aparecem no site).
  - O progresso de cada save fica em cache na memória até o próximo **Recarregar**. Cada exportação também grava o `progresso.json` por `exportar.gravar` (`validar_destino`).
  - **Recarregar:** chama o `copiar_amostras` com o `config.local.toml` (a pasta de saves é só lida), limpa o cache, roda o exportador e devolve o JSON com um campo `recarga` (quantas cópias novas surgiram). Sem config, não copia e avisa.
- **`web/`** (`index.html`, `app.js`, `style.css`), sem framework e sem build:
  - topo com % total e barra, última missão, data do save, autosave, dinheiro e o estado da leitura do corpo;
  - seletor de save (data, missão, %, autosave e slot) e botão Recarregar;
  - categorias na ordem do catálogo (colecionáveis, desafios, compêndio e lendários primeiro). Cada grupo é um bloco recolhível com contagem, barra e o mínimo do 100%; cartas de cigarro agrupadas por conjunto; no compêndio, também os registros do save;
  - item lido = caixa marcada (verde) ou pendente (laranja); item `null` = cinza, tracejado, "não lido do save". A contagem de uma categoria soma **só os grupos lidos**, para não misturar "não lido" com pendente;
  - filtro "Mostrar só pendentes";
  - nenhum texto fixo no HTML: tudo vem de `data/i18n/pt-BR.json` (21 textos novos de interface). Nenhuma imagem, fonte ou ícone de terceiros (regra 5).
- **Regra 1:** a guarda estática `test_escrita_so_em_funcoes_protegidas_por_validar_destino` agora também varre `server/`.
- Dependência nova só de desenvolvimento: `httpx` (PyPI), exigido pelo `TestClient` do FastAPI. `pytest` ganhou `pythonpath = ["."]` para importar `server`.
- `.claude/launch.json`: duas configurações de preview (`site` na porta 8000 e `site-so-cabecalho` na 8001), usadas para a conferência no navegador.

**Arquivos criados ou alterados**

Novos: `server/__init__.py`, `server/app.py`, `web/index.html`, `web/app.js`, `web/style.css`, `tests/test_server.py` e `.claude/launch.json`. Alterados: `data/i18n/pt-BR.json`, `tests/test_somente_leitura.py`, `pyproject.toml`, `README.md`, `PLANO.md` e `PROGRESSO.md`. Fora do git: `progresso.json` (regravado pelo site) e as cópias novas em `samples/atual/`.

**Como foi validado** (critério "pronto quando" da etapa 7)

| Critério | Resultado |
|---|---|
| `uvicorn server.app:app --host 127.0.0.1` sobe sem erro | subiu na porta 8000 (configuração `site`, que roda exatamente esse comando) e serviu a página. |
| `pytest tests/test_server.py`: `GET /api/progresso` devolve 200 com o JSON | `test_get_progresso_devolve_200_com_json_valido`: 200, JSON válido contra o schema, o save mais recente por padrão, e o mesmo JSON gravado no `progresso.json`. |
| `POST /api/recarregar` atualiza a data de geração | `test_recarregar_atualiza_a_data_de_geracao`: antes do Recarregar o cache devolve o mesmo `gerado_em`; depois, `gerado_em` é maior, o copiador foi chamado uma vez com o config e a pasta de amostras, e o `GET` seguinte devolve o JSON novo. `test_recarregar_pega_save_novo_copiado`: um save novo copiado vira o padrão, e um save escolhido continua escolhido. |
| No navegador, só com o cabeçalho: "39,1%", "Arcádia para Amadores" e as categorias como "não lido do save" | `python -m server.app --porta 8001 --so-cabecalho`: a página mostrou **39,1%**, **Arcádia para Amadores**, autosave "sim", dinheiro "não lido do save", leitura do corpo "desligada (só o cabeçalho)", e cada categoria e item como "não lido do save" (ex.: "Colecionáveis: não lido do save · 184"). `test_amostra_so_cabecalho` repete isso com o SRDR30015. |
| No navegador, com a chave | Colecionáveis 46/184 (cartas 14/144, esculturas 10/10, ossos 22/30), Desafios "não lido do save · 90", Compêndio 59/98, Lendários 12/16; missões, estranhos, eventos e acampamento "sem catálogo de itens ainda". Os números batem com a saída do exportador da etapa 6. |
| Seletor e Recarregar no navegador | trocar para o SRDR30000 mostrou 38,6%. O Recarregar copiou da pasta de saves um salvamento automático novo, de hoje, que passou a ser o padrão (39,1%, mesma missão); clicando de novo, "0 cópias novas de saves". Uma foto da pasta de saves (tamanho, data e SHA-1 dos 68 arquivos) tirada antes e depois dos cliques ficou **idêntica**. |
| Regras 1 e 5 | `test_saves_so_abertos_em_rb` (espião em `open`: tudo o que é aberto na pasta de amostras é `"rb"`), `test_saida_em_profiles_e_recusada`, `test_host_externo_e_recusado`, `test_main_escuta_so_em_127_0_0_1`, `test_html_sem_texto_fixo_e_chaves_de_i18n_existem`; guarda estática estendida ao `server/`; `verificar_arquivo` do hook nos 10 arquivos novos ou alterados: **0 problemas**. |
| Suíte completa | `pytest`: **170 passed, 1 skipped** (o teste do executável real, que só roda com `RDR2_TESTAR_EXE=1`). As guardas do `conftest.py` não acusaram mudança na pasta de saves nem no executável. |

```
tests/test_server.py .......................                             [100%]
23 passed
...
170 passed, 1 skipped in 65.60s
```

**Problemas e decisões**

- **Contagem de "novas cópias":** o `copiar_amostras` devolve todos os slots processados, inclusive os que já estavam copiados. A primeira versão do Recarregar dizia "12 arquivos novos" sem nenhum save novo. Agora o servidor compara a pasta antes e depois e só conta as cópias que surgiram (`test_copiar_do_config_lista_so_copias_novas`).
- **Rótulos iguais no seletor:** os slots 30000 e 30001 têm o mesmo título; o rótulo agora termina com o slot.
- **Contagem por categoria:** o total do catálogo inclui grupos ainda sem leitura (ex.: apanhadores de sonhos). Para não parecerem pendentes, a contagem da categoria soma só os grupos lidos e uma linha diz quantos grupos ainda não são lidos.
- **Save novo copiado:** o Recarregar trouxe o salvamento automático de hoje para `samples/atual/`. Ele é o padrão do site agora. Os testes da etapa 6 continuam passando com ele presente.
- **Aviso do Starlette:** o `TestClient` emite um aviso de depreciação que sugere o pacote `httpx2`. Mantive o `httpx` (é o que a versão instalada do FastAPI usa); só aparece nos testes.
- `.claude/launch.json` não tem nada pessoal (comandos e portas). Ele entra no próximo commit, a menos que você prefira deixá-lo fora.
- Nenhum commit foi feito nesta sessão (as etapas 6 e 7 continuam sem commit).

**O que ficou para depois**

- **Você:** decidir o commit das etapas 6 e 7 (o hook de privacidade já passou nos arquivos novos).
- **Você:** conferir a grafia dos nomes em PT-BR com o jogo, agora visível no site; corrigir é só editar `data/i18n/pt-BR.json`.
- Desafios, apanhadores de sonhos, relíquias, plantas, peixes e missões: catálogo e/ou par de saves pelo [PROTOCOLO_DIFF.md](docs/PROTOCOLO_DIFF.md). Cada campo novo aparece no site sem mudança na interface.
- Roadmap (PLANO.md): R2 (inspetor de missões), R3 (tradução), R4 (honra e dinheiro), R1 e R5 adiados.

### 2026-12-16 — Etapa 6: exportador `progresso.json`

**O que foi feito**

- **`rdr2save/exportar.py`** (versionado): `python -m rdr2save.exportar <save> [-o progresso.json] [--chave] [--campos] [--so-cabecalho]`.
  - Lê o cabeçalho (etapa 2) sempre. Lê o corpo só com a chave de `keys/` e o mapa local `relatorios/campos.local.json`. Sem um dos dois, ou com `--so-cabecalho`, todo valor do corpo fica `null`, e `leitura.corpo` diz o motivo (`desligado`, `sem_chave`, `sem_mapa_local`, `chave_nao_confere`, `formato_inesperado`).
  - Só descriptografa e percorre a seção `CODE`, onde estão todos os campos confirmados (cerca de 1 s por save).
  - Acha cada item do catálogo pelo **joaat do nome interno** (campo `chave`), calculado na hora. Por isso não foi preciso uma tabela id → nome, e o catálogo não tem hashes.
  - Valida a saída contra o schema e grava por `validar_destino` (recusa `Profiles`, a pasta de saves e a do jogo). O save é aberto só em `"rb"`.
  - Também expõe `exportar()`, que a etapa 7 vai chamar no botão "recarregar".
- **Schema:** `schema/progresso.schema.json` (JSON Schema 2020-12) e `docs/SCHEMA.md`: `fonte`, `cabecalho`, `leitura`, `geral` e `categorias` → `grupos` → `itens` (`id`, `concluido`, `medalha`). Cada grupo aponta o campo de `campos.md` que o sustenta.
- **Catálogo** (`data/catalogo/`, escrito por nós, em ordem de prioridade da decisão 7):
  - colecionáveis: 144 cartas de cigarro (12 conjuntos × 12, nome interno `DOCUMENT_CIG_CARD_<CONJUNTO>_<N>`), 10 esculturas rupestres e 30 ossos de dinossauro (ícones do mapa); apanhadores de sonhos, relíquias e plantas exóticas ainda sem itens;
  - desafios: 9 categorias × 10 etapas, ainda sem leitura (estado `null`);
  - compêndio: 98 animais com nome interno `cmpndm_*` (os 178 registros do save são contados mesmo sem nome);
  - lendários: os 16 animais, pelo ícone riscado do mapa (inclui o Tatanka, que o compêndio ainda não nomeia);
  - missões, estranhos e acampamento: só a categoria, sem itens (roadmap R2 e R5).
- **i18n:** `data/i18n/pt-BR.json` com 424 nomes (itens, grupos, categorias e textos da interface). O JSON do progresso só guarda `id`.
- **Achados novos** (registrados em `docs/campos.md`):
  - **cartas de cigarro por nome:** as 2 cartas dos pares da sessão 2 resolvem para o padrão `DOCUMENT_CIG_CARD_<CONJUNTO>_<N>`. Com ele, as cartas do save são contadas e nomeadas: 14 → 15 → 16 nos saves S1 → S2 → S3, como no seu relato;
  - **ossos de dinossauro:** pelo padrão de nome são 30 ícones (00 a 29). No `SRDR30015` são 22 ativos e 8 inativos. A contagem anterior (21 + 8) usava só os 29 nomes que o trainer tinha.
- Os nomes internos foram conferidos com as strings do trainer, lidas de novo só em memória (`"rb"`), sem gravar nada delas no projeto. Os 98 nomes do compêndio resolvem no save atual.
- Dependência nova só de desenvolvimento: `jsonschema` (PyPI), no `pyproject.toml` e no `.venv`.

**Arquivos criados ou alterados**

Novos: `data/campos_pso.json` (caminhos publicados), `rdr2save/exportar.py`, `tests/test_exportar.py`, `schema/progresso.schema.json`, `docs/SCHEMA.md`, `data/catalogo/{colecionaveis,desafios,compendio,lendarios,missoes,estranhos,acampamento}.json` e `data/i18n/pt-BR.json`. Alterados: `pyproject.toml`, `tests/test_pso.py`, `docs/campos.md`, `README.md`, `PLANO.md` e `PROGRESSO.md`. Fora do git: `progresso.json` e `relatorios/progresso_so_cabecalho.json`.

**Como foi validado** (critério "pronto quando" da etapa 6)

| Critério | Resultado |
|---|---|
| `python -m rdr2save.exportar samples/…SRDR30015 -o progresso.json` gera um JSON válido contra o schema | gerou `progresso.json`; `jsonschema.validate` contra `schema/progresso.schema.json`: **válido**. Saída abaixo. |
| `pytest tests/test_exportar.py` passa | **21 passed** (18 sintéticos e 3 com amostras). |
| Com só o cabeçalho, todo campo não lido é `null` | `test_so_cabecalho_todo_campo_nao_lido_e_null` (sintético) e `test_amostra_so_cabecalho_tudo_null` (SRDR30015 com `--so-cabecalho`): todo `concluido`, `concluidos` e o dinheiro são `null`, e `campos_lidos` é `[]`. `test_exportar_estados_do_corpo` faz o mesmo sem chave, sem mapa local e com chave errada. |
| Um campo com valor exige uma entrada CONFIRMADA em `campos.md` | `test_valor_preenchido_exige_campo_confirmado_em_campos_md` lê a tabela de `campos.md` e exige **CONFIRMADO** para cada campo de `campos_lidos` e para o grupo de cada item preenchido. `test_todo_grupo_com_fonte_aponta_campo_confirmado` confere o catálogo inteiro. `test_amostra_atual_com_corpo` repete a conferência no save real. |
| Ponta a ponta sem dado real | `test_exportar_ponta_a_ponta_sintetico`: save sintético cifrado com chave aleatória e mapa local inventado → só as 2 esculturas do save sintético saem `true`. |
| Regra 1 | `test_exportar_so_abre_o_save_em_rb`; `test_cli_grava_json_valido_e_recusa_profiles` (destino em `Profiles` gera `DestinoProibido`, sem criar a pasta). As guardas do `conftest.py` não acusaram mudança na pasta de saves nem no executável. |
| Regra 5 | `test_catalogo_sem_hashes`; `test_hashes_do_esquema_nao_aparecem_em_arquivos_versionados` (também nos arquivos novos); `verificar_arquivo` do hook nos 19 arquivos novos ou alterados: **0 problemas**. `git check-ignore progresso.json` devolve o caminho. |
| Suíte completa | `pytest`: **144 passed, 1 skipped**; depois da publicação dos caminhos, **145 passed, 1 skipped**. |

Saída do comando (as categorias sem catálogo foram omitidas aqui):

```
cabeçalho: Arcádia para Amadores (39.1%), autosave=True
corpo: lido; campos lidos: cartas_de_cigarro, compendio_animais, dinheiro_inventario, esculturas_rupestres, icones_mapa, inventario_quantidade, lendarios_mapa, ossos_dinossauro
  colecionaveis/cartas_de_cigarro: 14/144
  colecionaveis/esculturas_rupestres: 10/10
  colecionaveis/ossos_dinossauro: 22/30
  desafios/desafios_bandido: não lido (10 no catálogo)
  ... (as outras 8 categorias de desafios: idem)
  compendio/compendio_animais: 59/98 (save: 105/178 registrados)
  lendarios/animais_lendarios: 12/16
gravado: progresso.json
```

Na outra jogada (`30003`), o exportador dá 2/16 lendários (urso e castor), 0/10 esculturas e 7 cartas, o que bate com `campos.md`.

**Problemas e decisões**

- **Só "registrado" no compêndio:** o significado do 1º marcador ("estudado") ainda é HIPÓTESE em `campos.md`, então ele não é exportado. `concluido` de um animal = registrado.
- **Lendários pelo mapa, e não pelo compêndio:** os dois são CONFIRMADOS, mas só o ícone do mapa cobre os 16 (o registro 166 do compêndio continua sem nome).
- **Item fora das listas = `null`:** um ícone que não está nem na lista de ativos nem na de inativos sai `null`, e não `false`. No save atual, todos os itens do catálogo estão em uma das listas.
- **Cartas vendidas (HIPÓTESE):** o campo confirmado é "possuir a carta". Se vender um conjunto completo tirar as cartas do inventário, o checklist vai mostrá-las como não possuídas. Vale conferir quando você vender um conjunto.
- **Nomes em PT-BR escritos por nós:** a grafia dos animais, dos conjuntos de cartas e das categorias de desafios ainda **não foi conferida com o jogo** (decisão 8). Os ids não dependem disso, então corrigir um nome é só editar `data/i18n/pt-BR.json`.
- **Nomes internos no repositório:** o catálogo publica nomes internos de itens e ícones (`cmpndm_*`, `MAP_*`, `DOCUMENT_CIG_CARD_*`). São nomes de itens do jogo (a regra 5 permite usar nomes de itens), mas foram conferidos com as strings do trainer. Nenhum hash e nenhum caminho do esquema entram no repositório.
- **Caminhos dos campos — decidido (complemento no mesmo dia):** você decidiu publicar (opção a). Os caminhos que o exportador usa (inventário, id do dinheiro, compêndio com os 2 marcadores e as 2 listas de ícones) foram para `data/campos_pso.json`, versionado, e passaram a ser o padrão do `--campos`. Os caminhos de hipóteses e ruído continuam só em `relatorios/campos.local.json`. A guarda `test_hashes_do_esquema_nao_aparecem_em_arquivos_versionados` agora aceita hashes do esquema só nesse arquivo, e `test_catalogo_sem_hashes` o deixa de fora. Teste novo: `test_mapa_publicado_tem_as_listas_do_exportador`. Com o `campos.local.json` renomeado temporariamente, a suíte passou (**145 passed, 1 skipped**) e o exportador leu o corpo igual, o que mostra que um clone com a chave não precisa de nenhum arquivo local além dela.
- A guarda estática da regra 1 (`test_escrita_so_em_funcoes_protegidas_por_validar_destino`) trata qualquer chamada `.replace(...)` como escrita de arquivo. O `datetime.replace` foi trocado por `isoformat(timespec="seconds")`.
- Nenhum commit foi feito nesta sessão.

**O que ficou para depois**

- **Etapa 7** (site local), a próxima do plano. Ela usa `exportar.exportar()` no botão "recarregar" e os nomes de `data/i18n/pt-BR.json`.
- **Você:** conferir a grafia dos nomes em PT-BR com o jogo (compêndio, conjuntos de cartas, categorias de desafios), quando for conveniente.
- Desafios, apanhadores de sonhos, relíquias, plantas, peixes e missões: catálogo e/ou par de saves pelo [PROTOCOLO_DIFF.md](docs/PROTOCOLO_DIFF.md).

### 2026-12-16 — Etapa 5 encerrada

- Você declarou a etapa como feita. Campos mapeados: dinheiro, inventário, compêndio de animais (registrado/estudado), cartas de cigarro, lendários (compêndio e mapa), esculturas rupestres e ossos de dinossauro (`docs/campos.md`).
- **Adiados (R1 e R5 do PLANO.md):** roupas do caçador e melhorias do acampamento. Voltam só se surgir uma fonte que dispense ação no jogo.
- **Saves de teste:** não são mais necessários no jogo. As cópias ficam em `samples/pares/`. Pela regra 1, apagar os 9 slots de teste (SRDR30002, 30005–30012) fica com você.
- **Próxima etapa:** 6 (exportador `progresso.json`).

### 2026-12-16 — Etapa 5 (complemento): trainer, esculturas e lendários pelo mapa

- **Fonte:** o trainer Rampage, na pasta do jogo. Os arquivos de lista dele são de objetos e roupas. Os nomes úteis estão como texto dentro do `Rampage.asi`. As strings (~33 mil) foram extraídas **só em memória**, lendo o arquivo em `"rb"`; nada foi copiado para o projeto. 939 delas têm joaat presente no save.
- **Achado principal:** uma estrutura da `CODE` com 2 listas de ícones do mapa (ativos e inativos), cada ícone pelo joaat do nome `MAP_*`:
  - **esculturas rupestres:** as 10 (`MAP_COLLECTABLE_ROCK_CARVING_00`–`09`) estão na lista de ativos no save atual e na de inativos na outra jogada. **CONFIRMADO** pelo seu relato (todas encontradas);
  - **lendários:** os 12 que você caçou têm o ícone "riscado" (`_CROSS`) ativo; os 4 restantes (Tatanka, jacaré, puma, antilocapra) estão inativos. **CONFIRMADO**, e bate com o compêndio;
  - **ossos de dinossauro:** 21 ativos e 8 inativos. **CONFIRMADO** pelo seu relato (todos os disponíveis para o Arthur foram coletados). Que os inativos sejam do epílogo é hipótese;
  - também aparecem pontos de interesse (fazendas, marcos, descobertas), úteis mais tarde.
- **Compêndio:** com as strings do trainer, 60 dos 178 animais ganham nome. O registro 166 (Tatanka?) continua sem nome.
- **Significado dos marcadores do compêndio:** o "registrado" está ligado nos lendários caçados mesmo sem estudo. Você não estudou o lobo, o que confirma esse caso; o alce provavelmente também não foi estudado.

### 2026-12-16 — Etapa 5 (complemento): lendários e esculturas sem pares?

- **Pergunta sua:** achar os lendários e as esculturas sem jogar, já que você caçou todos os lendários disponíveis para o Arthur e pegou todas as esculturas.
- **Tentativas, só leitura e sem pares:**
  - grupos de 10 e ~16 marcadores ligados no save atual e diferentes na outra jogada: o único candidato de 16 é uma lista que cresce (28 registros no `30003`), e não uma coleção fixa;
  - inteiros com 8 a 20 bits todos ligados: nenhum.
- **Descoberta:** os ids de itens são o **joaat do nome interno** do jogo, confirmado em 3 de 3 itens e em 10 modelos de animal (`docs/FORMATO.md`). Com a lista de nomes internos, lendários, esculturas, cartas e animais do compêndio se identificam por cálculo, sem pares.
- **Lista pública (sua escolha):** fonte localizada, `femga/rdr3_discoveries` no GitHub (sem licença declarada). Nada foi baixado: a lista de ícones do inventário só foi exibida na tela. Os nomes de ícone dos lendários (15, padrão `animal_legendary_*`) e 10 variações de prefixo **não bateram** com nenhum valor dos saves. Ícone não é item: falta achar no repositório a lista dos nomes de item (ou de estatísticas e awards) e pedir seu OK para baixá-la.
- **Continuação (com seu OK para a lista pública):** em vez de baixar arquivos, cada lista do `femga/rdr3_discoveries` foi **lida de passagem** (sem gravar em disco). Calculei o joaat de todos os nomes e contei os acertos no save. A lista de ícones do inventário acerta 628 nomes, e a de estatísticas, 219. O mais importante foi o padrão de nome do compêndio, `cmpndm_*`. Montando nomes nesse padrão, achei:
  - a antilocapra estudada: o registro 109 é `cmpndm_bajapronghorn`, e o 108 resolve como `cmpndm_sonoranpronghornf` (talvez um dos animais fosse de outra subespécie);
  - **15 dos 16 lendários** (registros 162–177, `cmpndm_legendary_<animal>`). No save atual: 10 com os dois `bool` ligados, alce e lobo só com o 2º, e jacaré, puma, antilocapra lendária e o 166 (não resolvido) com nenhum. Você confirmou que caçou alce e lobo, o que inverte a primeira leitura. O 2º `bool` é o **registrado** (caçado ou estudado) e o 1º é o **estudado**: o 1º nunca aparece ligado sem o 2º nos 4 saves. **Lendários caçados: CONFIRMADO** (os 12 caçados têm o 2º ligado, os 4 não caçados não têm) em `docs/campos.md`.
  - Esculturas rupestres: ainda não encontradas. Só o cartão de visita da missão delas está no inventário.
- **Ideia sua para depois:** usar os dados do trainer instalado (só leitura dos arquivos dele, sem tocar no processo do jogo).
- **Bloqueio:** não temos os nomes internos dos lendários e das esculturas. Chutar padrões de nome não achou nenhum. Pegar esses nomes de uma fonte pública ou do jogo precisa da sua decisão (pergunta pendente).

### 2026-12-16 — Etapa 5: sessão 2 (cartas de cigarro) e fim da etapa

**O que foi feito**

- **Dinheiro confirmado na tela:** o valor que o jogo mostra no P6 é igual ao registro do inventário (em centavos). O outro campo não é o dinheiro da tela.
- **Sessão 2:** 3 saves (SRDR30010, 30012, 30011, nessa ordem pelo título), copiados para `samples/pares/`. Pelo seu relato: S1→S2, 1 maço de cigarros de primeira ($5,00) com 1 carta; S2→S3, outro maço ($5,00) com 1 carta e 1 reanimador equino ($9,50). A primeira análise, sem o relato, só via duas compras misturadas. Com o relato, cada item do inventário foi separado:
  - **cartas de cigarro:** cada carta é um **item próprio do inventário** (id por hash), que entra com quantidade 1; uma carta nova em cada par;
  - **cigarros:** +10 por maço; **reanimador equino:** 2 → 3; **dinheiro:** −500 e −1.450, que batem com os preços;
  - um campo da `S003` subiu exatamente o valor gasto (+500, +1.450) e um contador de estatística subiu +1 e +2 (itens comprados?). Os dois ficam como hipótese.
- Os caminhos com hash foram para `relatorios/campos.local.json` (local), e `docs/campos.md` ganhou 5 linhas.

**Como foi validado** (critério "pronto quando" da etapa 5)

| Critério | Resultado |
|---|---|
| `pytest tests/test_diff.py` passa com pares sintéticos | **17 passed** |
| Par real de "pegar 1 carta de cigarro": o script aponta um campo nas 2 repetições e fora do controle, e ele entra em `campos.md` como CONFIRMADO | `diff S1 S2 --repeticao S2 S3 --controle P1 P2 --familia`: o registro novo do inventário com quantidade 1 (a carta) aparece no sinal; na repetição, outro registro novo com quantidade 1 (a outra carta); nenhum no controle. Entrou em `campos.md` como `cartas_de_cigarro`, **CONFIRMADO**. |
| Campos de prioridade já confirmados | compêndio de animais (sessão 1) e cartas de cigarro (sessão 2), mais dinheiro e inventário como calibração |
| Suíte | `pytest`: **124 passed, 1 skipped**; nenhum hash do esquema em arquivo versionado; pasta de saves e executável sem mudança |

**Problemas e decisões**

- A sessão teve 3 saves em vez de 4, e a carta veio da compra do maço, e não do chão. O campo é "possuir a carta", que é o que o checklist precisa.
- **Nomes das cartas:** o save só traz o id (hash) de cada carta. Para mostrar "qual carta" no site, a etapa 6 precisa de uma tabela id → nome. Uma ideia a testar: os ids podem ser o joaat do nome interno do item, e aí a tabela se calcula.
- **Etapa 5 dada como concluída**, porque o critério foi atingido. Desafios, lendários e os outros colecionáveis seguem pelo mesmo protocolo, um par de cada vez, quando você quiser (esforço ≈ P por campo).

**O que ficou para depois**

- Sessões de desafios e lendários (protocolo, sessões 3 e 4) e de ossos/apanhadores/esculturas.
- Decisão pendente sobre publicar os caminhos dos campos (PLANO.md).
- Etapa 6 (exportador), a próxima do plano.

### 2026-12-16 — Etapa 5: sessão 1 de pares (dinheiro e compêndio)

**O que foi feito**

- Você jogou a sessão 1 do protocolo: 6 saves (P1–P6), 2 compras de damasco enlatado a $0,75 e o estudo da antilocapra macho e fêmea. Houve um salvamento automático entre P4 e P5.
- `copiar_amostras --listar` localizou os slots pelo horário do título. As datas dos arquivos eram quase iguais (o jogo regravou todos juntos), então a ordem por data do arquivo não é confiável. Os 7 slots (com `.bak`) foram copiados com `--slot` para `samples/pares/`.
- **Dinheiro (calibração):** é um registro da lista do inventário na `CODE`, com a quantidade em **centavos** (`u64`): saldo − 75 − 75. O delta −75 aparece nas duas compras e não aparece no controle. O damasco entra como registro novo do inventário (1 → 2). Dois contadores de "total gasto" sobem +75. Há um segundo campo (lista de estatísticas) que também cai 75, mas fica sempre a uma distância constante. Qual dos dois é o dinheiro da tela ainda está **pendente**.
- **Compêndio de animais:** é uma lista de 178 registros na `CODE` (id do animal por hash e 2 `bool`). Estudar a antilocapra macho ligou os 2 `bool` do registro [108]; a fêmea, os do [109]. O controle não muda nenhum registro da lista. **CONFIRMADO.**
- **Método:** cada repetição liga um registro diferente, então o cruzamento por caminho exato não acha o compêndio. Entrou `--familia` no `diff.py`, que casa as repetições pelo caminho sem os índices de array (teste novo `test_familia_casa_registros_diferentes_da_mesma_lista`).
- **Ruído novo:** a viagem entre P4 e P5 muda coordenadas e listas de histórico, que o controle parado não cobre. O par do compêndio ficou com 235 campos de sinal, quase todos desse ruído. O protocolo da sessão 2 pede um controle com viagem parecida.
- Os caminhos com hash dos campos ficaram em `relatorios/campos.local.json` (ignorado pelo git), porque a decisão sobre publicá-los está pendente. O `docs/campos.md` descreve os campos sem hashes.

**Arquivos criados ou alterados**

`rdr2save/diff.py` (`--familia`), `tests/test_diff.py`, `docs/campos.md`, `docs/PROTOCOLO_DIFF.md`, `docs/FORMATO.md`, `samples/LEIAME.md`, `PLANO.md` e `PROGRESSO.md`. Fora do git: `samples/pares/` (14 arquivos), `relatorios/diff5_*` e `relatorios/campos.local.json`.

**Como foi validado**

| Critério | Resultado |
|---|---|
| Campo de dinheiro com o delta esperado nas 2 repetições e fora do controle | `diff P2 P3 --repeticao P3 P4 --controle P1 P2`: o registro do dinheiro tem Δ = −75 nos dois pares. O preço que você informou ($0,75) bate. |
| Campo de compêndio nas 2 repetições e fora do controle | com `--familia`, os registros [108] e [109] da lista de 178 aparecem no sinal. Nos 7 saves da sessão, só eles mudam na lista, cada um no passo certo. |
| Critério da etapa ("pegar 1 carta de cigarro") | **Pendente**: é a sessão 2 (colecionáveis). |
| Suíte | `pytest`: **124 passed, 1 skipped**; nenhum hash do esquema em arquivo versionado; as guardas da pasta de saves e do executável não acusaram nada. |

**Problemas e decisões**

- O compêndio e o dinheiro ficam na `CODE`, e não nas seções `S`. A hipótese "progresso nas `S`" caiu (`FORMATO.md`, hipótese 2).
- Qual dos 2 `bool` do compêndio é "visto" e qual é "estudado" é hipótese. Os dois ligaram juntos porque os animais eram novos.

**O que ficou para depois**

- **Você:** dizer quanto dinheiro o jogo mostra ao carregar o P6 (SRDR30009): qual dos dois valores candidatos.
- **Você:** jogar a sessão 2 (colecionáveis) do protocolo, com o controle depois de uma viagem parecida.
- Decisão pendente sobre publicar os caminhos dos campos (PLANO.md).

### 2026-12-16 — Etapa 5: mapeamento por diferença (parte sem jogo)

**O que foi feito**

- **Esquema PSO decodificado** (`rdr2save/pso.py`, versionado). A hipótese 1 da etapa 4 está confirmada: cada seção agora é lida como campos tipados, e não como bytes soltos.
  - `PMAP`: raiz, lista de blocos e tipo de cada bloco.
  - `PSCH`: estruturas, membros (hash, tipo, subtipo, offset, `ref`) e enums.
  - `PSIN`: lido a partir da raiz, seguindo ponteiros, arrays (4 subtipos) e mapas.
  - Cada campo folha sai com caminho (hashes da raiz até o campo), tipo, offset absoluto, tamanho e valor.
  - Nas 6 amostras distintas, as 10 seções são lidas **sem nenhum aviso**: todo bloco é alcançado a partir da raiz, nenhum campo se sobrepõe a outro e nenhum caminho se repete. São cerca de 130 mil campos na `CODE` e de 768 a 11.518 por seção `S`.
- **Achados do formato** (detalhes e evidências em `docs/FORMATO.md`, seção "Esquema PSO"):
  - Os ponteiros têm 8 bytes, e o offset fica dividido entre as duas palavras. Só somando a 2ª palavra os offsets acima de 4 KiB caem dentro dos blocos.
  - Os 2 bits altos do byte de subtipo estendem o offset para estruturas acima de 64 KiB. Só a estrutura de dados da `S000` usa isso. Sem essa leitura, 11 campos se sobrepunham; com ela, os 50 membros ocupam exatamente o trecho livre da estrutura.
  - Valores em big-endian em todas as seções. Nas seções `S`, cada `s32`/`f32` ocupa 8 bytes, e os arrays aparecem expandidos.
  - Correção de uma hipótese da etapa 4: o hash da tabela `RSAV` é o da estrutura intermediária entre a raiz e os dados, e não o da raiz (conferido nas 54 seções `S`).
- **`rdr2save/diff.py`** (versionado), `python -m rdr2save.diff A B [--repeticao C D] [--controle E F] [--delta N] [--soltos] [--cifrado]`:
  - **modo descriptografado:** compara campo a campo pelo caminho, mostra tipo, antes, depois e delta, e dá uma dica (contador ±1, flag liga/desliga, bits que mudaram);
  - **modo cifrado** (sem chave): lista os blocos de 16 bytes que mudaram;
  - **sinal** = muda no par principal e em todas as repetições, e não muda em nenhum controle. Bytes fora de campo (preenchimento com lixo de memória) ficam fora do sinal, salvo com `--soltos`;
  - o resumo vai para a tela, e a lista completa vai para `relatorios/diff5_*.md` e `.json`. A escrita passa por `validar_destino`, que recusa a pasta de saves, `Profiles` e a pasta do jogo. Os saves são abertos só em `"rb"`.
- **Ruído medido com as amostras atuais:** entre saves seguidos sem ação, só a `CODE` muda. São 295 campos em `30000` × `30001` e 14 em `30003` × `30004`, mais 1.911 e 1.603 bytes fora de campo. Já em `30000` × `30015` (38,6% → 39,1%), 8 das 9 seções `S` mudam. Conclusão: o progresso deve estar nas seções `S`, onde o ruído é zero.
- **`copiar_amostras`:** grupo novo `pares` (`samples/pares/`).
  - `--listar` mostra os slots da pasta de saves (data, hora, tamanho e título), lendo só o cabeçalho em `"rb"`.
  - `--slot S1 S2…` copia slots avulsos para `pares/`, sem editar o config.
- **Documentos:** `docs/PROTOCOLO_DIFF.md` (roteiro de jogo), `docs/campos.md` (tabela ainda sem campos, mais o ruído de base), `README.md`, `samples/LEIAME.md` e `config.example.toml`.
- **Proteção nova:** `test_hashes_do_esquema_nao_aparecem_em_arquivos_versionados` procura os mais de 10 mil hashes do esquema das amostras em todos os arquivos versionados (e nos novos não ignorados). A busca já achou e removeu 2 hashes reais que estavam como exemplo numa docstring.

**Arquivos criados ou alterados**

Novos: `rdr2save/pso.py`, `rdr2save/diff.py`, `tests/pso_sintetico.py`, `tests/test_pso.py`, `tests/test_diff.py`, `docs/PROTOCOLO_DIFF.md` e `docs/campos.md`. Alterados: `rdr2save/copiar_amostras.py`, `tests/test_somente_leitura.py`, `docs/FORMATO.md`, `README.md`, `samples/LEIAME.md`, `config.example.toml`, `PLANO.md` e `PROGRESSO.md`. Fora do git: relatórios de diff (gerados numa pasta temporária durante a análise).

**Como foi validado** (critério "pronto quando" da etapa 5)

| Critério | Resultado |
|---|---|
| `pytest tests/test_diff.py` passa com pares sintéticos | **16 passed**. Os pares sintéticos imitam o protocolo: o contador muda no par e na repetição, a flag só no par e o float de ruído também no controle. O sinal sobra só com o contador. Os testes também cobrem a ida e volta com arquivos cifrados por chave aleatória, a chave errada, o modo cifrado, o CLI gravando só na pasta de relatórios e recusando `Profiles`, e a abertura dos saves só em `"rb"`. Com as amostras: saves seguidos só mudam a `CODE`; `30000` × `30015` muda seções `S`; o modo cifrado dá os mesmos 1.974 blocos da etapa 3. |
| Par real "pegar 1 carta de cigarro": o script aponta um campo nas 2 repetições e fora do controle, e ele entra em `campos.md` como CONFIRMADO | **Pendente: depende de você jogar.** O roteiro está em `docs/PROTOCOLO_DIFF.md`. A sessão 1 começa por dinheiro (calibração) e compêndio, e os colecionáveis vêm na sessão 2. |
| Leitura do esquema | `pytest tests/test_pso.py`: **13 passed** (8 sintéticos, inclusive ponteiro com offset acima de 4 KiB e membro além de 64 KiB; 5 com amostras: sem avisos, sem sobreposição, todo bloco alcançado, bits altos só na `S000` e nenhum hash do esquema em arquivo versionado). |
| `copiar_amostras --listar` e `--slot` | 3 testes novos em `test_somente_leitura.py`: listar só abre em `"rb"` e não cria nada; `--slot` copia só para `pares/`; destino em `Profiles` é recusado (código 3) sem criar a pasta. A pasta de saves real continuou idêntica. |
| Hook de privacidade | `verificar_arquivo` do hook nos 13 arquivos novos ou alterados: 0 problemas. |
| Suíte completa | `pytest`: **123 passed, 1 skipped** (o teste do executável real, que só roda com `RDR2_TESTAR_EXE=1`). As guardas do `conftest.py` não acusaram mudança na pasta de saves nem no executável. |

Exemplo de saída (`30000` × `30001`, com `30003` × `30004` de controle):

```
par principal, por seção (campos mudados / campos em A / B):
  CODE: 2206 / 130091 / 130091
  S000: 0 / 11518 / 11518
  ... (S001 a S008: 0)
mudanças no par principal: 2206
  das quais 1911 são bytes fora de campo, deixados fora do sinal (use --soltos)
descartadas pelo controle: 6
SINAL: 289
```

**Problemas e decisões**

- **Hashes do esquema fora do repositório:** a etapa 4 decidiu não publicar esses hashes. Mas os campos só têm hash como nome, e o exportador público da etapa 6 precisaria deles. Ficou registrado como pergunta pendente no PLANO.md. Até a decisão, os caminhos ficam só em `relatorios/`, e um teste garante isso.
- **Bytes fora de campo:** na `CODE`, cerca de 35 mil bytes não zero ficam fora de qualquer campo. Quase todos estão em 4 estruturas, em posições de preenchimento ou no início das estruturas (parecem endereços de memória). Eles mudam a cada save, por isso ficam fora do sinal por padrão. Nas seções `S` sobram de 2 a 692 bytes por seção.
- **Tipos sem significado conhecido:** os tipos 19 e 36 (16 bytes) são lidos como 4 `f32`, e o 31 como `u64`. Os tamanhos estão confirmados; os significados, não.
- **Arrays de elementos reordenados** aparecem como muitas mudanças (o elemento 0 vira o 2 e vice-versa) em listas da `CODE`. O controle desconta isso quando a lista também muda sem ação.
- **Unidade do dinheiro:** que o valor esteja em centavos é hipótese. O par de calibração vai confirmar.
- Nenhum commit foi feito nesta sessão.

**O que ficou para depois**

- **Você:** jogar a sessão 1 do `docs/PROTOCOLO_DIFF.md` (6 saves em espaços vazios, uns 15 minutos) e me mandar as anotações.
- **Eu, depois disso:** copiar os slots com `--slot`, rodar os diffs, confirmar o campo do dinheiro (calibração) e o do compêndio e registrá-los em `campos.md`. Depois vêm as sessões 2 a 4 (colecionáveis, desafios, lendários).
- **Decisão sua:** publicar ou não os caminhos (hashes) dos campos (PLANO.md, "Perguntas pendentes").

### 2026-12-16 — Etapa 4: spike de descriptografia

**O que foi feito**

- **Chave:** a pergunta pendente sobre a chave da fonte HTOS ficou sem resposta, então segui pelo caminho já autorizado pela decisão 3: procurar a chave no `RDR2.exe` local, só lendo o arquivo. Cada janela de 32 bytes das seções de dados do PE (`.data`, `.rdata`, `_RDATA`) foi testada como chave AES-256 contra o bloco Z. **Uma única** candidata, na seção `.data`, cifra 16 zeros no bloco Z, em cerca de 25 s. A chave da fonte pública não foi baixada nem usada.
- **Descriptografia:** o corpo é AES-256-ECB a partir de `0x110`, **sem compressão**. O bloco Z vira 16 zeros, e o bloco P vira 16 bytes `FF`: é um buffer de 64 KiB de `FF` na seção `CODE`, que só aparece na jogada atual.
- **Estrutura do texto plano:** marca `RSAV` (versão 3), tabela de seções e 10 seções contíguas (`CODE`, `S000`…`S008`), cada uma com marca de início, um contêiner PSO da RAGE (`PSIN`, `PMAP`, `PSCH`, `PSIG`, `CHKS`), preenchimento `0x70` e marca de fim (`ENDC`/`ENDS`). A última marca termina exatamente no fim do arquivo. Isso explica os achados da etapa 3: o "último bloco repetido" é a marca `ENDS`, e os deslocamentos por blocos inteiros vêm das seções completadas até múltiplo de 16.
- **Achados para a etapa 5:** entre saves seguidos sem ação, **só a seção `CODE` muda** (5.614 bytes em `30000` × `30001`; 3.161 em `30003` × `30004`). O esquema `PSCH` das seções `S` é idêntico em todas as amostras, inclusive de jogadas diferentes. O hash de cada entrada da tabela aparece no índice do `PSCH` da própria seção (45 de 45).
- `rdr2save/crypto.py` (**versionado**): carrega a chave de `keys/`, valida pelo bloco Z, descriptografa, lê a tabela `RSAV`, confere o contêiner inteiro (`verificar_estrutura`) e grava o dump em `dumps/` por `validar_destino`. O CLI imprime só offsets, tamanhos, contagens e entropia.
- `rdr2save/localizar_chave.py` (**local, fora do git** via `.git/info/exclude`): a rotina de busca no executável. Ela grava `keys/rdr2_pc.key` e `keys/rdr2_pc.json` (seção, offset, SHA-1 e tamanho do executável), sem imprimir a chave. Pela decisão da regra 5 no fim desta etapa, ela fica só local.
- **Proteções novas:**
  - `validar_destino` aceita pastas proibidas extras, e `protecoes_locais()` acrescenta a pasta do jogo. Toda escrita nova (dump e chave) recusa a pasta de saves, qualquer `Profiles` e a pasta do jogo.
  - O `conftest.py` também confere o tamanho e a data do executável no início e no fim da suíte.
  - O hook de commit lê `keys/*.key` e recusa arquivos ou mensagens com a chave em forma bruta, em hex (com ou sem separadores, `0x`, `\x`) ou em base64, sem mostrá-la.
- `docs/FORMATO.md`: as hipóteses da etapa 3 que a descriptografia confirmou mudaram de status, e entraram as seções Spike, Texto plano (contêiner RSAV) e Hipóteses levadas para a etapa 5.
- Dependência nova: `cryptography` (PyPI), no `pyproject.toml` e no `.venv`.

**Arquivos criados ou alterados**

Versionados: `rdr2save/crypto.py`, `rdr2save/copiar_amostras.py` (`validar_destino` com pastas proibidas, `Config.executavel`, `protecoes_locais`), `tools/verificar_commit.py`, `tests/test_crypto.py`, `tests/test_somente_leitura.py`, `tests/test_verificar_commit.py`, `tests/conftest.py`, `pyproject.toml`, `docs/FORMATO.md`, `README.md`, `PLANO.md` e `PROGRESSO.md`. Locais (fora do git): `rdr2save/localizar_chave.py`, `tests/test_localizar_chave.py`, `.git/info/exclude`, `keys/rdr2_pc.key`, `keys/rdr2_pc.json` e `dumps/`.

**Como foi validado** (critério "pronto quando (sucesso)" da etapa 4)

| Critério | Resultado |
|---|---|
| `pytest tests/test_crypto.py` mostra que o bloco conhecido descriptografa para `00×16` | **16 passed**. `test_bloco_z_vira_16_zeros` confere as 6 amostras distintas; `test_bloco_p_vira_preenchimento_ff` confere o bloco P nas 3 da jogada atual. |
| `python -m rdr2save.crypto samples/…SRDR30015 --dump dumps/` gera um arquivo com estrutura visível (tags ou strings ASCII, entropia < 6 nas regiões de dados) | gerou `dumps/2026-12-10_SRDR30015.bin` (790.832 bytes, ignorado pelo git). Saída: marca `RSAV`, versão 3, 10 seções com os 5 blocos PSO cada, `entropia_corpo` 4,502, `entropia_max_psin` 5,609, 1.038 strings ASCII e `problemas: []`. Nas 6 amostras distintas, a entropia máxima de um `PSIN` vai de 5,0 a 5,61 (`test_amostras_texto_plano_com_entropia_de_dados`). |
| Estrutura nas 11 amostras | `test_amostras_estrutura_rsav_completa`: a chave confere pelo bloco Z e `verificar_estrutura` não acusa nada. |
| Localizador | `tests/test_localizar_chave.py` (local): **5 passed** com `RDR2_TESTAR_EXE=1`, inclusive `test_exe_real_tem_uma_unica_candidata`. Nos testes sintéticos, o executável e a amostra só são abertos em `"rb"`, e a gravação fica só em `keys/`. |
| A chave não vaza | `test_chave_nao_aparece_em_arquivos_versionados` procura a chave (bruta, hex, base64 e hex sem separadores) em todos os arquivos versionados; o hook recusa a chave (`test_hook_recusa_chave_de_keys`, `test_chave_em_varias_formas_e_recusada`). Nenhuma saída de comando imprime a chave. |
| Suíte completa | `pytest`: **91 passed, 1 skipped** (o teste com o executável real, que só roda com `RDR2_TESTAR_EXE=1`). As guardas do `conftest.py` não acusaram mudança na pasta de saves nem no executável. |

**Problemas e decisões**

- **Pergunta pendente sobre a chave do HTOS:** não foi preciso respondê-la. O caminho autorizado (executável local) deu certo na primeira varredura.
- **Publicar a rotina de busca?** Decisão sua no fim da etapa (regra 5): **fica só local.** `localizar_chave.py` e o teste dela seguem fora do git via `.git/info/exclude`. O `crypto.py` publicado não sabe achar a chave, só usá-la.
- **Não ficam no repositório:** o offset da chave no executável fica só em `keys/rdr2_pc.json`, porque publicá-lo equivale a publicar a rotina; e os hashes das estruturas do esquema ficam fora do `FORMATO.md`, como bytes do save (regra 5).
- O hash do rodapé `CHKS` não foi verificado. O plano só pede documentação, e não reescrevemos saves.
- A instalação do pacote `cryptography` veio do PyPI. A busca leva cerca de 6 µs por candidata; a varredura das seções de dados testa cerca de 4 milhões de janelas, porque as que repetem demais os bytes são puladas antes.
- O `sys.stdout.reconfigure` dos CLIs novos só roda quando existe, para os testes poderem capturar a saída com `StringIO`.
- Comandos das verificações pontuais citadas no `FORMATO.md` (hash da tabela no `PSCH`, esquemas iguais entre amostras, diff por seção): feitos com `crypto.ler_rsav` e `crypto.descriptografar` num script descartável. Eles viram código na etapa 5, junto com o diff por seção.

**O que ficou para depois**

- **Decisão sua:** publicar ou não a rotina que acha a chave (veja "Perguntas pendentes" no PLANO.md).
- Etapa 5: decodificar `PSCH`/`PMAP` e mapear campos com pares de saves (o protocolo com o passo a passo para você jogar vem nessa etapa). A etapa 6 já pode começar só com o cabeçalho.

### 2026-12-16 — Etapa 3: análise estrutural do binário

**O que foi feito**

- `rdr2save/analise.py`: análise sem descriptografar, sempre lendo os saves em `"rb"`:
  - campos da região `0x100`: zeros em `0x100`, data Unix (`u32` BE) em `0x104`, `u32` zero em `0x108` e checksum em `0x10C`, recalculado e conferido (`checksum_cabecalho`);
  - entropia por janela de 4 KB e por região de 64 KB;
  - blocos de 16 bytes repetidos, com contagem, primeiro e último offset e maior sequência. Os blocos aparecem só como rótulos `R1`, `R2`… e nunca como bytes;
  - prova de alinhamento (`repeticoes_desalinhadas`): conta janelas desalinhadas que se repetem sem que o par de blocos alinhados se repita;
  - comparação bloco a bloco (`comparar`): regiões alteradas quando os tamanhos são iguais, e alinhamento por âncoras (blocos únicos nos dois arquivos) quando há dados inseridos ou movidos.
- CLI `python -m rdr2save.analise samples/` gera em `relatorios/` (ignorado pelo git) um `mapa_<save>.md` por conteúdo distinto, os `diff_*.md` dos três pares do plano e um `indice.md`. A escrita passa por `validar_destino` (regra 1).
- `docs/FORMATO.md` ganhou as seções Região `0x100`, Corpo cifrado, Evidências de ECB, Mapa de mudanças, Fontes públicas consultadas e Hipóteses levadas para a etapa 4.
- Principais conclusões (detalhes e evidências no `FORMATO.md`):
  - **`0x10C` é um checksum joaat encadeado** do marcador e dos 8 bytes de `0x104`. O método veio do código público do HTOS, e a nossa implementação reproduz o valor nas **11 de 11** amostras.
  - **`0x104` é a data do save em segundos Unix**, de 46 a 55 s antes do horário do título.
  - **O corpo (`0x110` até o fim) é uma cifra de bloco determinística alinhada a 16 bytes, com a mesma chave em todos os saves.** Nenhuma repetição fora do alinhamento, e 324 blocos cifrados se repetem nas 6 amostras distintas, inclusive de jogadas diferentes.
  - Na jogada atual, o "bloco P" forma uma sequência de exatamente 64 KiB. Entre `30000` e `30001`, o corpo só começa a mudar em `0x10680`.
  - Entre saves de tamanhos diferentes (`30000` × `30015`), 75,7% dos blocos reaparecem deslocados por blocos inteiros. O texto plano deve ser dividido em seções com tamanho múltiplo de 16 (hipótese).

**Arquivos criados ou alterados**

`rdr2save/analise.py`, `tests/test_analise.py`, `docs/FORMATO.md`, `PLANO.md` (status) e `PROGRESSO.md`. Fora do git: `relatorios/` (mapas, diffs e índice).

**Como foi validado** (critério "pronto quando" da etapa 3)

| Critério | Resultado |
|---|---|
| `python -m rdr2save.analise samples/` | gerou `relatorios/mapa_<save>.md` para as 6 amostras distintas (os `.bak` idênticos aparecem só no índice), 3 `diff_*.md` e o `indice.md`, em cerca de 3 s. `git check-ignore relatorios/indice.md` devolve o caminho. |
| `FORMATO.md` com as seções Cabeçalho, Região `0x100`, Corpo cifrado, Evidências de ECB e Fontes públicas consultadas | presentes, cada item marcado CONFIRMADO (com teste ou relatório) ou HIPÓTESE (com o que falta). |
| `pytest tests/test_analise.py` confirma que todo bloco repetido está alinhado a 16 bytes | **16 passed**. `test_amostras_blocos_repetidos_alinhados` verifica o alinhamento e zero repetições desalinhadas nas 6 amostras. Os testes sintéticos mostram que o método detecta repetição desalinhada quando ela existe e que a comparação acha inserções de blocos. |
| Suíte completa | `pytest`: **64 passed**; a guarda do `conftest.py` não acusou mudança na pasta de saves. |

**Problemas e decisões**

- **Fonte pública com a chave:** o `rstar_crypt.py` do HTOS (GPL-3.0) traz a chave AES de PC. O código foi lido com os bytes da chave mascarados na saída. A chave **não** foi copiada, gravada nem usada: testar a chave é a hipótese 1 da etapa 4, e a distribuição dela segue a regra 5. Do HTOS vieram só a descrição do método (offsets, joaat, `RSAV`, `CHKS`). O código do projeto é nosso, e o joaat é o algoritmo público de Jenkins, sem cópia de código GPL.
- A semente fixa do joaat dos blocos `CHKS` aparece no código público, mas ficou fora do `FORMATO.md` por cautela. Ela só importa na etapa 4.
- A página do deepwiki sobre o HTOS recusou o acesso automático (HTTP 429). O código foi lido direto no GitHub, com `gh api`.
- Na prova de alinhamento, os deslocamentos de 1–3 e 13–15 bytes dão coincidências esperadas ao acaso (cerca de 1 em 256 por par de blocos vizinhos). Por isso o teste usa os deslocamentos de 4–12, em que uma coincidência tem chance de 2⁻³².
- Os relatórios ficam fora do git, mas também não trazem bytes: os blocos viram rótulos, e um teste confirma que os blocos mais comuns não aparecem em hex. Os asserts dos testes com amostras reais também não imprimem bytes quando falham.
- A data em `0x104` difere do título em cerca de 50 s. A causa (outro relógio) ficou como hipótese.

**O que ficou para depois**

- Etapa 4 (spike de descriptografia). A hipótese mais barata é a chave da fonte pública, validada contra o bloco Z. Ela só será testada com o seu aval, porque envolve usar uma chave de terceiros (pergunta registrada em "Perguntas pendentes" do PLANO.md).
- A etapa 6 continua liberada só com o cabeçalho.

### 2026-12-16 — Etapa 2: parser do cabeçalho

**O que foi feito**

- `rdr2save/header.py`: lê só os primeiros `0x104` bytes (em `"rb"`), confere o marcador `00 00 00 04`, decodifica o título UTF-16LE até `00 00` e separa, por regex com grupos nomeados, o prefixo `(Salvamento Automático)`, a missão, o `%` e a data/hora (MM/DD/AA HH:MM:SS → ISO 8601). Título fora do padrão devolve os campos `null` com o título bruto; data impossível vira `null`; arquivo sem marcador levanta `CabecalhoInvalido`.
- CLI `python -m rdr2save.header <save>` imprime `autosave`, `missao`, `percentual` e `data` (`--titulo` inclui o título bruto).
- `docs/FORMATO.md` criado com a seção **Cabeçalho** (CONFIRMADO x HIPÓTESE).

**Arquivos criados ou alterados**

`rdr2save/header.py`, `tests/test_header.py`, `docs/FORMATO.md`, `PLANO.md` (status) e `PROGRESSO.md`.

**Como foi validado**

| Critério | Resultado |
|---|---|
| `pytest tests/test_header.py` | **10 passed**: 5 sintéticos (sem autosave, com autosave e parênteses no nome da missão, fora do padrão, data inválida, sem marcador), conferência das 11 amostras contra `samples/esperado.json` (título bruto e título remontado a partir dos campos), 3 amostras da jogada atual (autosave, missão, %, dia) e o CLI. |
| `python -m rdr2save.header samples/atual/2026-12-10_SRDR30015` | `{"autosave": true, "missao": "Arcádia para Amadores", "percentual": 39.1, "data": "2026-12-10T…"}` (horário omitido aqui pela regra 5). |
| Suíte completa | `pytest`: **48 passed**; a guarda do `conftest.py` não acusou mudança na pasta de saves. |

**Problemas e decisões**

- Os testes versionados só fixam missão, `%`, autosave e **dia**; o horário é comparado apenas com o `esperado.json` (ignorado), pela regra 5.
- A missão é capturada de forma não gulosa até o último ` (NN.N%) - `, então nomes com parênteses funcionam.
- Sem fuso horário na data: o título não traz fuso (hipótese: horário local do PC).
- Ainda não confirmado em jogo: se a missão do título é a última concluída e se o `%` é o do menu (registrado como HIPÓTESE no `FORMATO.md`).

**O que ficou para depois**

- Etapa 3 (análise estrutural; completa o `FORMATO.md`). A etapa 6 já pode usar este parser.

### 2026-12-16 — Etapa 1: estrutura, `.gitignore` e cópia das amostras

**O que foi feito**

- `git init` (branch `main`). O primeiro commit contém **só** o `.gitignore`.
- E-mail noreply do GitHub configurado **só neste repositório** (`git config user.email`), e não no global.
- Hook de privacidade versionado em `.githooks/` (`pre-commit` e `commit-msg`), ativado com `git config core.hooksPath .githooks`. Os dois chamam `tools/verificar_commit.py`, que recusa:
  - arquivos em `samples/` (exceto `LEIAME.md`), `keys/`, `dumps/`, `relatorios/` e `capturas/`;
  - `*.dll`, `*.exe`, `*.key`, `*.bin` e `*.bak`;
  - nomes de arquivos da pasta de saves (`SRDR3*`, `PRDR3*`, `Player` etc.) e arquivos locais (`config.local.toml`, `progresso.json`, `manifest.json`, `esperado.json`);
  - imagens fora de `web/` e binários acima de 100 KB;
  - e-mail de commit que não seja `@users.noreply.github.com`;
  - o nome do usuário do Windows, o ID do perfil e a pasta do jogo, procurados no caminho e no conteúdo (UTF-8 e UTF-16) dos arquivos e na mensagem de commit. Os termos vêm do `config.local.toml` em tempo de execução. A mensagem de erro mostra só o número do termo, e não o termo.
- `rdr2save/copiar_amostras.py`: lê `config.local.toml` e copia os slots com os `.bak`. Os slots `30000`, `30001` e `30015` vão para `samples/atual/`; `30002.bak`, `30003` e `30004` vão para `samples/outras/`. As cópias se chamam `AAAA-MM-DD_<nome>` e mantêm a data de modificação. O script confere o SHA-1 de cada cópia com o do original e grava `samples/manifest.json` (tamanho, SHA-1, data) e `samples/esperado.json` (título bruto e SHA-1). Os saves são abertos só em `"rb"`, e qualquer destino dentro de `Profiles` ou da pasta de saves é recusado com `DestinoProibido`, antes de qualquer escrita.
- Ambiente `.venv` com Python 3.12.10; `pip install -e .[dev]` instalou fastapi, uvicorn e pytest.
- `samples/LEIAME.md`: build `13773296` e tabela dos saves (missão, %, capítulo e data, sem horário).

**Arquivos criados ou alterados**

`.gitignore`, `.gitattributes`, `.githooks/pre-commit`, `.githooks/commit-msg`, `pyproject.toml`, `README.md`, `config.example.toml`, `tools/verificar_commit.py`, `rdr2save/__init__.py`, `rdr2save/copiar_amostras.py`, `samples/LEIAME.md`, `tests/conftest.py`, `tests/test_somente_leitura.py`, `tests/test_verificar_commit.py`, `PLANO.md` (status) e `PROGRESSO.md`. Fora do git: `config.local.toml`, `.venv/`, as cópias em `samples/atual/` e `samples/outras/`, `samples/manifest.json` e `samples/esperado.json`.

**Como foi validado** (critérios "pronto quando" da etapa 1)

| Critério | Resultado |
|---|---|
| `pytest tests/test_verificar_commit.py` | passa. O hook, instalado num repositório temporário, recusa um commit com arquivo em `samples/`, com o ID do perfil (fictício) num `.md`, com o usuário na mensagem e com e-mail pessoal, e aceita um commit limpo. |
| `git log --stat` | o primeiro commit tem só o `.gitignore` (1 arquivo). |
| `git status` | nada em `samples/` aparece além do `LEIAME.md`. |
| `py -3.12 -m venv .venv` e `pip install -e .[dev]` | terminaram sem erro. |
| `python -m rdr2save.copiar_amostras` | copiou 11 arquivos e criou o `manifest.json`. Uma conferência à parte confirmou que **11 de 11** cópias têm SHA-1 igual ao original. |
| `git check-ignore samples/SRDR30015` | devolve o caminho (ignorado). |
| `pytest tests/test_somente_leitura.py` | passa. Copiar com destino em `Profiles` gera erro sem escrever nada; espionando `open`, todos os acessos à pasta de saves são `"rb"`; uma cópia real para uma pasta temporária deixa a pasta de saves idêntica (tamanho, data e SHA-1 de todos os arquivos); e uma análise estática confirma que toda escrita do pacote passa por `validar_destino`. |
| Suíte completa | `pytest`: **38 passed**. O `conftest.py` também fotografa a pasta de saves no início e no fim da suíte e falha se algo mudar. |

**Problemas e decisões**

- **Remoto público:** criado e enviado em 2026-12-16, depois da sua autorização: https://github.com/sennags/rdr2-save-inspec. Antes do envio, uma auditoria do histórico não encontrou dados pessoais nem dados de save.
- O hook foi versionado em `.githooks/` com `core.hooksPath`, em vez de um arquivo solto em `.git/hooks/`. Assim ele entra no repositório e qualquer clone pode ativá-lo. Também foi acrescentado um hook `commit-msg`, porque a regra 5 proíbe os termos pessoais nas mensagens de commit.
- Além dos termos do plano (usuário do Windows e ID do perfil), o hook também recusa a pasta do jogo, que vem do caminho do executável.
- Entraram no `.gitignore` itens que o plano não listava: `*.egg-info/`, gerado pelo `pip install -e`.
- `.gitattributes` com `eol=lf`, para que os hooks não quebrem com CRLF no Windows.
- Quando o mesmo slot é copiado de novo no mesmo dia com conteúdo diferente, a cópia nova recebe o sufixo `_2`, e a antiga é preservada. Uma cópia idêntica não é duplicada.
- O `esperado.json` só ganha entradas novas e nunca reescreve as existentes, para que os valores esperados dos testes não acompanhem uma mudança silenciosa.
- O `copiar_amostras` lê o título bruto (UTF-16LE em `0x04`) só para preencher o `esperado.json`. O parser de verdade é a etapa 2.
- Ressalva: se o jogo salvar enquanto a suíte roda, a guarda do `conftest.py` acusa mudança na pasta de saves. Nesse caso, rode de novo com o jogo fechado.

**O que ficou para depois**

- Etapa 2 (parser do cabeçalho); a etapa 3 pode correr em paralelo.
