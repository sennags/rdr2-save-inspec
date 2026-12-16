# PROGRESSO

Registro do andamento das etapas do [PLANO.md](PLANO.md). Uma entrada por sessão de trabalho: data, etapa, o que foi feito, evidência (comando ou teste) e próximo passo.

| Etapa | Status | Última atualização |
|---|---|---|
| 1 — Estrutura, `.gitignore` e cópia das amostras | concluída | 2026-12-16 |
| 2 — Parser do cabeçalho | concluída | 2026-12-16 |
| 3 — Análise estrutural | concluída | 2026-12-16 |
| 4 — Spike de descriptografia | concluída (sucesso) | 2026-12-16 |
| 5 — Mapeamento por diferença | pendente | — |
| 6 — Exportador | pendente | — |
| 7 — Site local | pendente | — |

## Registro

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
