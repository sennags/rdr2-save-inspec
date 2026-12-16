# PROGRESSO

Registro do andamento das etapas do [PLANO.md](PLANO.md). Uma entrada por sessão de trabalho: data, etapa, o que foi feito, evidência (comando ou teste) e próximo passo.

| Etapa | Status | Última atualização |
|---|---|---|
| 1 — Estrutura, `.gitignore` e cópia das amostras | concluída | 2026-12-16 |
| 2 — Parser do cabeçalho | concluída | 2026-12-16 |
| 3 — Análise estrutural | concluída | 2026-12-16 |
| 4 — Spike de descriptografia | pendente | — |
| 5 — Mapeamento por diferença | pendente | — |
| 6 — Exportador | pendente | — |
| 7 — Site local | pendente | — |

## Registro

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
