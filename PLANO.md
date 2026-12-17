# PLANO — Leitor local de progresso do RDR2 (modo história, PC/Steam)

Objetivo: ler os arquivos de save do Red Dead Redemption 2 (modo história), extrair o progresso por engenharia reversa do formato e mostrar tudo num site local, no estilo de checklist de 100%.

O que o site deve mostrar, **na medida em que o save permitir**: % total, última missão, missões concluídas e medalhas, desafios, compêndio, colecionáveis e lendários. A referência são os checklists de 100% (missões, estranhos, desafios, coleções, lendários, acampamento). Honra e dinheiro ficam fora da prioridade (decisão de 2026-12-16).

Andamento: [PROGRESSO.md](PROGRESSO.md). Formato do save (fatos e hipóteses): `docs/FORMATO.md` (criado na etapa 3).

---

## Regras invioláveis

1. **Saves originais são somente leitura.** As amostras são copiadas para `./samples/` e todo o trabalho usa só as cópias. Nada é escrito na pasta `Profiles` nem em qualquer arquivo do jogo. Todo código abre os saves com `open(..., "rb")`. Um teste confirma que nenhum caminho de escrita aponta para `Profiles`.
2. **Nada sensível é versionado nem publicado.** Chaves, trechos do executável, saves e dados derivados deles (dumps descriptografados, `progresso.json` real) ficam fora do git, via `.gitignore`. Testes que dependem de amostra ou chave são pulados (`pytest.skip`) quando o arquivo não existe.
3. **Só modo história e offline.** Nada toca no Red Dead Online, nos servidores da Rockstar ou no processo do jogo em execução (sem injeção, sem leitura de memória do processo). Os arquivos `PRDR3*` (provavelmente fotos), `cloudsavedata.dat`, `Player`, `ProfileSettings` e `cfg.dat` ficam fora do escopo, salvo decisão explícita.
4. **Fatos x hipóteses.** Tudo o que for descoberto do formato vai para `docs/FORMATO.md`, com cada item marcado como **CONFIRMADO** (com o teste, script ou evidência que o prova) ou **HIPÓTESE** (com o que falta para confirmar). Nenhum campo do `progresso.json` é preenchido por suposição: o que não foi lido do save fica `null`.

5. **Repositório público: nada local ou derivado do jogo é publicado.** Além do que a regra 2 já exclui:
   - **Caminhos e IDs pessoais:** caminhos com o nome do usuário do Windows, o ID do perfil da Rockstar e o caminho do jogo ficam em `config.local.toml`, ignorado pelo git. O repositório traz só `config.example.toml`, com valores genéricos.
   - **Chave e bytes do executável:** nunca aparecem em código, testes, docs, issues ou mensagens de commit. O `FORMATO.md` pode descrever o *método* (ex.: "AES-256-ECB, chave de 32 bytes, validada contra o bloco de zeros"), mas não publica a chave nem trechos do binário.
   - **Dados derivados de save:** dumps descriptografados, `progresso.json` real e hashes das amostras ficam fora. O `manifest.json` com SHA-1 fica em `samples/`, também ignorado.
   - **Outros arquivos da pasta de saves:** `PRDR3*` (fotos), `cloudsavedata.dat`, `Player`, `ProfileSettings`, `cfg.dat` e `KeyMappings` podem ter IDs de conta ou de dispositivo. Ficam no `.gitignore` mesmo fora do escopo, caso sejam copiados por engano.
   - **Saídas de análise e de diff:** tabelas de entropia, mapas de blocos e relatórios de comparação trazem bytes do save. Vão para `relatorios/`, ignorado pelo git. No repositório entram só os scripts e as conclusões do `FORMATO.md`, descritas sem valores brutos: offsets, tamanhos e contagens são permitidos; bytes do save não.
   - **Identidade no git:** os commits deste repositório usam o e-mail "noreply" do GitHub, configurado só nele (`git config user.email …@users.noreply.github.com`). O teste do hook verifica isso.
   - **Hábitos de jogo:** nos arquivos versionados, as datas dos saves aparecem só com o dia, sem o horário. Os valores exatos usados pelos testes (títulos completos, hashes) ficam em `samples/esperado.json`, ignorado pelo git.
   - **Material da Rockstar e de terceiros:** nada de mapas, ícones, fontes, logotipos, capturas ou imagens do jogo ou de sites de fãs, e nada de textos copiados de guias ou wikis. O catálogo é escrito por nós; usar nomes de itens e missões é permitido. Para o mapa (roadmap R2), usamos coordenadas próprias e, se houver imagem, ela vem da instalação local ou de uma fonte externa, sem cópia no repositório.
   - **Bibliotecas proprietárias:** se a etapa 4 precisar do Oodle (`oo2core*.dll`), ele é carregado da pasta do jogo em tempo de execução e nunca copiado para o projeto.
   - **Arquivos locais de ferramenta:** `.venv/`, `__pycache__/`, `.pytest_cache/`, logs, `.claude/settings.local.json`, configurações do editor e capturas de tela do site (podem mostrar caminhos locais).
   - **Distribuição da chave (decidida no fim da etapa 4):** a ferramenta publicada não traz a chave. A opção mais segura é obtê-la na hora, a partir do `RDR2.exe` de quem usa. Publicar ou não a rotina que localiza a chave no executável é uma zona cinzenta em relação aos termos da Rockstar. **Decidido no fim da etapa 4 (2026-12-16): a rotina fica só local, fora do repositório público.**
   - **Verificação automática:** um hook de `pre-commit` (script em `tools/verificar_commit.py`) recusa o commit se encontrar arquivos em `samples/`, `keys/`, `dumps/` ou `relatorios/`, arquivos `*.dll`, `*.exe`, imagens fora de `web/`, binários acima de 100 KB, e-mail de commit diferente do noreply, o ID do perfil ou o nome do usuário em arquivos versionados (os valores a procurar vêm do `config.local.toml`, então o próprio hook também não os expõe). Este `PLANO.md` e o `PROGRESSO.md` passam pelo mesmo filtro. Esse script roda também como teste no `pytest`.

---

## Decisões (respostas de 2026-12-16)

| # | Pergunta | Decisão |
|---|---|---|
| 1 | Quais amostras usar | As da **jogada atual**, "Arcádia para Amadores": `SRDR30000`, `SRDR30001` e `SRDR30015` (capítulo 2) vão para `samples/atual/`. `30002.bak`, `30003` e `30004` vão para `samples/outras/`, só para testes técnicos. Eles não aparecem no site. |
| 2 | Copiar os `.bak` | Sim. |
| 3 | Ler o executável do jogo | Autorizado, **só leitura**, na etapa 4, se não houver documentação pública suficiente. Nada do executável vai para o repositório. |
| 4 | Limite do spike | 8 h ou 2 sessões, o que vier primeiro. |
| 5 | Build do jogo | `13773296` (Steam). Vai para `samples/LEIAME.md` e `docs/FORMATO.md`. |
| 6 | Git | `git init` na etapa 1, com remoto **público** no GitHub. O `.gitignore` entra no **primeiro** commit, antes de qualquer outro arquivo. |
| 7 | Prioridade do mapeamento | Primeiro **colecionáveis, desafios, compêndio e lendários**. Dinheiro e honra não precisam. Os temas seguintes estão no roadmap. |
| 8 | Idioma | Catálogo em PT-BR, com a grafia do jogo. Haverá tradução no futuro, então os itens usam `id` estável e os nomes ficam em arquivos por idioma desde já. |
| 9 | Executável | Caminho informado (biblioteca Steam, `RDR2.exe`), só leitura e só na etapa 4. O caminho fica só em `config.local.toml`, nunca em arquivos versionados, inclusive este plano. |
| 10 | Capítulo atual | Capítulo 2. |

A etapa 1 foi feita em 2026-12-16, numa sessão separada do planejamento.

---

## O que a inspeção inicial mostrou (2026-12-16, somente leitura)

Scripts de inspeção executados fora do projeto, lendo os saves sem alterá-los. Estes resultados ainda não estão em `docs/FORMATO.md`. Eles entram lá na etapa 3, junto com o script que os reproduz.

**Diferenças em relação aos "fatos já verificados":**

- Hoje existem os slots `SRDR30000`, `30001`, `30003`, `30004` e `30015`. O `SRDR30002` existe **só como `.bak`**. Os outros slots não existem.
- Em todos os pares, o `.bak` é **idêntico byte a byte** ao arquivo principal (mesmo SHA-1), exceto no `30002`, que só tem o `.bak`.
- Os tamanhos variam: 782.384, 789.392, 790.832 e 792.528 bytes. Todos são múltiplos de 16.
- A data no título segue o formato **MM/DD/AA** (ex.: `12/10/26` = 10 de dezembro de 2026, conferido com a data de modificação do arquivo).
- As amostras parecem vir de pontos diferentes do jogo, talvez de jogadas diferentes:

| Arquivo | Título (sem o horário, regra 5) | Data do arquivo |
|---|---|---|
| SRDR30000 | Arcádia para Amadores (38.6%) - 12/08/26 | 08/12 |
| SRDR30001 | Arcádia para Amadores (38.6%) - 12/08/26 | 08/12 |
| SRDR30002.bak | Ajudando um Irmão (61.5%) - 11/28/26 | 28/11 |
| SRDR30003 | Veneno Americano (83.3%) - 12/01/26 | 01/12 |
| SRDR30004 | Veneno Americano (83.3%) - 12/01/26 | 01/12 |
| SRDR30015 | (Salvamento Automático) Arcádia para Amadores (39.1%) - 12/10/26 | 10/12 |

**Estrutura observada no `SRDR30015`:**

- `0x00–0x03`: `00 00 00 04`. Em `0x04`: título em UTF-16LE terminado em `00 00`. Depois dele, zeros até `0x103`.
- `0x104`: 4 bytes não nulos, seguidos de 4 bytes `00`. A partir daí, dados de alta entropia até o fim do arquivo.
- A "entropia ~4,2 nos primeiros 64 KB" **não é texto nem estrutura legível**: de `0x1000` a cerca de `0x10010`, o arquivo repete **um único bloco de 16 bytes** milhares de vezes. Nos documentos ele é chamado de **bloco P** (provável preenchimento).
- Outro bloco, o **bloco Z** (provável trecho de zeros cifrado), aparece **8.353 vezes**, sempre em offsets múltiplos de 16 (de `0x1e0` a `0xbe060`).
- **Leitura disso (hipótese forte):** o arquivo parece cifrado com uma cifra de bloco de 128 bits em **modo ECB**, ou outro modo determinístico por bloco, alinhado ao offset 0. Nesse caso, blocos de texto plano iguais (zeros, preenchimento) viram blocos cifrados iguais. A cifra provável é AES. Isso ainda não está confirmado, porque não há chave nem descriptografia.
- **Comparação entre saves quase iguais:** `30000` e `30001` foram salvos com 3 segundos de diferença e diferem em só 1.974 de 49.337 blocos de 16 bytes (4%), concentrados em regiões a partir de `0x10680`. Entre `30003` e `30004`, são 1.369 blocos diferentes. **Conclusão provisória:** a mesma chave vale para todos os saves, sem IV ou sal por arquivo. Assim, o método de diferenças (etapa 5) já localiza **quais blocos** mudam, mesmo sem descriptografar. Ler o **valor** ainda exige descriptografar.
- Não há tags ASCII legíveis (como `CHKS` ou `PSIN`) no arquivo cifrado. Se a estrutura em blocos com tag existir, ela está dentro da parte cifrada.

**Ambiente:** o `python` padrão é o 3.10.11. O Python 3.12 está instalado e acessível por `py -3.12`. O Node 24 também está disponível, mas não é necessário.

---

## Escolha da stack do site: FastAPI + HTML/JS estático (sem Vite/React)

- O site só lê um arquivo (`progresso.json`) e mostra listas com caixas de seleção, barras de progresso e um botão "recarregar". Isso cabe em um `index.html`, um `app.js` e um `style.css`, sem framework.
- Tudo fica em Python: um só ambiente, um só comando para subir. Não há `node_modules` nem etapa de build.
- O FastAPI serve os arquivos estáticos e duas rotas: `GET /api/progresso` (lê o JSON) e `POST /api/recarregar` (roda o exportador sobre as cópias e devolve o JSON novo). O servidor escuta só em `127.0.0.1`.
- Vite + React só compensaria com muito estado de interface (filtros, mapa interativo, edição manual de checklist). Se isso aparecer, a troca afeta apenas a pasta `web/`.

---

## Estrutura prevista

```
rdr2 save inspec/
├─ PLANO.md, PROGRESSO.md, README.md
├─ pyproject.toml              # Python 3.12, deps: fastapi, uvicorn, pytest
├─ .gitignore                  # veja a lista abaixo
├─ config.example.toml         # caminhos genéricos; o real é config.local.toml (ignorado)
├─ tools/verificar_commit.py   # hook pre-commit da regra 5
├─ samples/                    # CÓPIAS dos saves (fora do git, exceto LEIAME.md)
│  ├─ LEIAME.md
│  ├─ atual/                   # jogada atual (capítulo 2)
│  └─ outras/                  # outras jogadas, só para testes técnicos
├─ keys/                       # (só se a etapa 4 avançar) fora do git
├─ relatorios/                 # saídas de análise e diff (fora do git)
├─ docs/
│  ├─ FORMATO.md               # fatos x hipóteses do formato
│  ├─ PROTOCOLO_DIFF.md        # roteiro para gerar pares de saves
│  └─ SCHEMA.md                # schema do progresso.json
├─ data/catalogo/              # listas de referência do 100% (ids), escritas à mão
├─ data/i18n/pt-BR.json        # nomes exibidos; outros idiomas depois
├─ rdr2save/                   # pacote Python
│  ├─ header.py                # etapa 2
│  ├─ analise.py               # etapa 3 (entropia, blocos repetidos, mapa)
│  ├─ crypto.py                # etapa 4 (só se der certo)
│  ├─ pso.py                   # etapa 5 (esquema PSO: campos tipados)
│  ├─ diff.py                  # etapa 5
│  ├─ exportar.py              # etapa 6
│  └─ copiar_amostras.py       # etapa 1 (lê Profiles, escreve só em samples/)
├─ server/app.py               # etapa 7 (FastAPI, só 127.0.0.1)
├─ web/index.html, app.js, style.css
└─ tests/
```

---

### Conteúdo previsto do `.gitignore`

```gitignore
# saves e outros arquivos da pasta Profiles (regras 1, 2 e 5)
samples/*
!samples/LEIAME.md
SRDR3*
PRDR3*
*.bak
cloudsavedata.dat
Player
ProfileSettings
cfg.dat
KeyMappings

# chave, executável e bibliotecas do jogo
keys/
*.exe
*.dll
*.key

# dados derivados dos saves
dumps/
relatorios/
*.bin
progresso.json

# configuração local (caminhos, ID do perfil)
config.local.toml

# ferramentas locais
.venv/
__pycache__/
.pytest_cache/
*.log
.claude/settings.local.json
.vscode/
.idea/
capturas/
```

---

## Etapas

Legenda de esforço: **P** ≈ até 2 h · **M** ≈ meio dia a 1 dia · **G** ≈ vários dias ou com resultado incerto.

### Etapa 1 — Estrutura, `.gitignore` e cópia das amostras
- **Objetivo:** criar o esqueleto do projeto e um ambiente Python 3.12 isolado, e copiar os saves para `samples/` de forma auditável.
- **Arquivos:** `pyproject.toml`, `.gitignore`, `README.md`, `config.example.toml`, `tools/verificar_commit.py`, `rdr2save/copiar_amostras.py`, `samples/LEIAME.md`, `tests/test_somente_leitura.py`, `tests/test_verificar_commit.py`.
- **Como:**
  - `git init` e um primeiro commit só com o `.gitignore`. O resto entra depois.
  - O script lê o caminho dos saves em `config.local.toml` e copia os slots com os `.bak`: os da jogada atual (`SRDR30000`, `30001` e `30015`) para `samples/atual/`, e `30002.bak`, `30003` e `30004` para `samples/outras/`. O nome de cada cópia segue o padrão `AAAA-MM-DD_<nome>`. Ele preserva a data do arquivo, registra SHA-1 e tamanho em `samples/manifest.json` e recusa qualquer destino dentro de `Profiles`.
  - O `LEIAME.md`, versionado, registra o build do jogo (`13773296`) e de que momento é cada save: missão, %, capítulo e data, sem horário.
  - O `samples/esperado.json`, ignorado pelo git, guarda os títulos completos e os SHA-1 usados pelos testes.
  - Configura o e-mail noreply do GitHub só neste repositório e instala o hook de `pre-commit`.
- **Depende de:** nada (decisões 1, 2 e 6 já respondidas).
- **Pronto quando:**
  - `pytest tests/test_verificar_commit.py` passa: o hook recusa um commit de teste com um arquivo em `samples/` e com o ID do perfil num `.md`;
  - `git log --stat` mostra o `.gitignore` no primeiro commit, e `git status` não lista nada em `samples/` além do `LEIAME.md`;
  - `py -3.12 -m venv .venv` e `pip install -e .[dev]` terminam sem erro;
  - `python -m rdr2save.copiar_amostras` cria `samples/manifest.json`, e o SHA-1 de cada cópia bate com o do original;
  - `git check-ignore samples/SRDR30015` devolve o caminho (o arquivo está ignorado);
  - `pytest tests/test_somente_leitura.py` passa: chamar a cópia com destino dentro de `Profiles` gera erro, e nenhum arquivo de `Profiles` muda de data ou hash durante a suíte.
- **Esforço:** P/M · **Status:** concluída em 2026-12-16 (38 testes passando; remoto público em https://github.com/sennags/rdr2-save-inspec; detalhes em [PROGRESSO.md](PROGRESSO.md)).

### Etapa 2 — Parser do cabeçalho
- **Objetivo:** extrair do bloco em texto plano: título bruto, se é salvamento automático, nome da última missão, % de conclusão e data e hora (formato MM/DD/AA).
- **Arquivos:** `rdr2save/header.py`, `tests/test_header.py`, seção "Cabeçalho" em `docs/FORMATO.md`.
- **Como:** ler `00 00 00 04` e depois UTF-16LE até `00 00`. Uma regex com grupos nomeados separa o prefixo `(Salvamento Automático)`, a missão, `(NN.N%)` e a data. Um título fora do padrão (outro idioma, por exemplo) devolve os campos como `null` e guarda o título bruto, sem levantar erro.
- **Depende de:** 1.
- **Pronto quando:** `pytest tests/test_header.py` passa com as amostras da jogada atual (valores esperados em `samples/esperado.json`, ignorado pelo git) e com 2 casos sintéticos: um título sem prefixo de autosave e um título que não segue o padrão. Além disso, `python -m rdr2save.header samples/…SRDR30015` imprime `{"autosave": true, "missao": "Arcádia para Amadores", "percentual": 39.1, "data": "2026-12-10T…"}`, com o horário do save.
- **Esforço:** P · **Status:** concluída em 2026-12-16 (10 testes novos, 48 na suíte; detalhes em [PROGRESSO.md](PROGRESSO.md)).

### Etapa 3 — Análise estrutural do binário
- **Objetivo:** mapear o arquivo sem descriptografar: regiões, campos em texto plano depois do título (`0x104…`), alinhamento, blocos repetidos e regiões que mudam entre saves. Pesquisar documentação pública sobre saves de jogos da engine RAGE (GTA V PC e RDR2) e sobre ferramentas abertas de save do RDR2, só para entender o formato.
- **Arquivos:** `rdr2save/analise.py`, `tests/test_analise.py`, `docs/FORMATO.md`.
- **Como:**
  - entropia por janela de 4 KB;
  - contagem de blocos de 16 bytes repetidos, com seus offsets;
  - campos candidatos em `0x100–0x10F`: tamanho, checksum, versão (comparar entre saves e com o tamanho do arquivo);
  - mapa das regiões que mudam entre as amostras, comparando bloco a bloco: `30000` × `30001`, `30003` × `30004`, `30000` × `30015`.
  - Cada achado entra no `FORMATO.md` como CONFIRMADO, com o comando que o reproduz, ou como HIPÓTESE.
- **Depende de:** 1 (pode andar em paralelo com a 2).
- **Pronto quando:** `python -m rdr2save.analise samples/` gera `relatorios/mapa_<save>.md`, ignorado pelo git, com as tabelas de entropia e repetição. O `FORMATO.md` tem as seções Cabeçalho, Região `0x100`, Corpo cifrado, Evidências de ECB e Fontes públicas consultadas, cada item marcado CONFIRMADO ou HIPÓTESE. `pytest tests/test_analise.py` confirma de novo que todo bloco repetido está alinhado a 16 bytes.
- **Esforço:** M · **Status:** concluída em 2026-12-16 (16 testes novos, 64 na suíte; checksum de `0x10C` e alinhamento ECB confirmados; detalhes em [PROGRESSO.md](PROGRESSO.md) e `docs/FORMATO.md`).

### Etapa 4 — SPIKE de descriptografia e descompressão (com limite de tempo)
- **Objetivo:** chegar a um texto plano legível do corpo do save, testando uma hipótese de cada vez.
- **Limite de esforço:** **8 horas de trabalho**, ou **2 sessões**, o que acabar primeiro (decisão 4).
- **Hipóteses, em ordem de custo:**
  1. **Ferramentas e documentação públicas:** verificar se existe descrição aberta do formato de save do RDR2 PC (algoritmo, posição da chave, checksum). Só consulta, sem baixar binários de fontes não confiáveis. Antes de baixar qualquer coisa, eu peço autorização.
  2. **AES-ECB com chave fixa:** o `.gitignore` já protege as chaves antes de qualquer teste. A validação é objetiva: o bloco Z precisa virar 16 bytes `00` e o bloco P precisa virar um padrão de preenchimento plausível. Os valores dos dois blocos são lidos das amostras em tempo de execução, nunca escritos em código ou documentação. Esses blocos funcionam como texto plano conhecido e permitem confirmar uma chave candidata em microssegundos.
  3. **Origem da chave:** se não houver fonte pública, procurar a chave no executável do jogo (`RDR2.exe`, caminho em `config.local.toml`), **na sua cópia local e só lendo o arquivo**. Isso inclui varrer candidatos de 32 ou 16 bytes contra o bloco de zeros conhecido. Nada do executável vai para o repositório. Autorizado pela decisão 3. A chave encontrada fica só em `keys/`, junto com o build `13773296`.
  4. **Depois de descriptografar:** procurar tags e cabeçalhos de blocos e testar descompressão (zlib/deflate, LZ4, Oodle). Se for Oodle, ele exige uma biblioteca proprietária. Isso entra no `FORMATO.md` como bloqueio, e o spike para nesse ponto.
  5. **Checksum:** só documentar. Como nunca escrevemos saves, não é preciso recalcular checksum.
- **Arquivos:** `rdr2save/crypto.py`, `tests/test_crypto.py` (pulado quando não há chave), `keys/` (ignorado pelo git), seção "Spike" em `docs/FORMATO.md`.
- **Depende de:** 3.
- **Pronto quando (sucesso):** `pytest tests/test_crypto.py` mostra que o bloco conhecido descriptografa para `00×16`, e `python -m rdr2save.crypto samples/…SRDR30015 --dump dumps/` gera um arquivo com estrutura visível (tags ou strings ASCII, entropia < 6 nas regiões de dados).
- **Pronto quando (critério de parada):** ao fim do limite sem texto plano legível, o `FORMATO.md` registra cada hipótese testada, o resultado e a evidência. O projeto segue para as etapas 6 e 7 **só com o cabeçalho**, e a etapa 5 passa a mapear apenas blocos cifrados (veja abaixo).
- **Esforço:** G (incerto) · **Status:** concluída em 2026-12-16, com sucesso e em 1 sessão. A chave saiu do `RDR2.exe` local e fica em `keys/`; a chave da fonte pública não foi usada. O corpo é AES-256-ECB, sem compressão, e o texto plano é um contêiner `RSAV` com 10 seções PSO. 28 testes novos (5 deles locais, junto com o localizador), 92 na suíte. Detalhes em [PROGRESSO.md](PROGRESSO.md) e `docs/FORMATO.md`.

### Etapa 5 — Mapeamento de campos por diferença
- **Objetivo:** associar ações do jogo a offsets ou campos, usando pares de saves que diferem em **uma única** ação.
- **Arquivos:** `docs/PROTOCOLO_DIFF.md`, `rdr2save/diff.py`, `tests/test_diff.py`, `docs/campos.md` (tabela de campo, offset, tipo, evidência e status). Acrescentados na execução: `rdr2save/pso.py` e `tests/test_pso.py` (leitura tipada do esquema), `tests/pso_sintetico.py` (saves sintéticos) e as opções `--listar` e `--slot` do `copiar_amostras`.
- **Protocolo para você seguir** (detalhado em `PROTOCOLO_DIFF.md`):
  1. Carregar um save, ficar parado num lugar seguro e salvar manualmente no slot A.
  2. Fazer **uma** ação. Pela ordem de prioridade (decisão 7):
     - **colecionáveis:** pegar 1 carta de cigarro, 1 osso de dinossauro, 1 apanhador de sonhos ou 1 escultura rupestre;
     - **desafios:** completar 1 etapa de um desafio (ex.: Caçador de Recompensas, Explorador);
     - **compêndio:** estudar ou abater 1 animal ainda não registrado; colher 1 planta nova;
     - **lendários:** abater 1 animal ou peixe lendário.
  3. Salvar logo em seguida no slot B, sem andar nem esperar além do necessário.
  4. Rodar `python -m rdr2save.copiar_amostras` e anotar em `samples/LEIAME.md` qual ação separa A de B.
  5. Repetir o mesmo par 2 vezes. Um controle "A → B sem ação nenhuma" mostra o ruído de fundo: tempo de jogo, posição, relógio do jogo.
- **Script:** `python -m rdr2save.diff A B [--controle C D]`. Ele lista as regiões que mudaram, descontando as que também mudam no controle. Funciona em dois modos:
  - **descriptografado** (se a etapa 4 der certo): mostra valores antes e depois como int32, float e uint8, e busca o delta esperado (ex.: dinheiro −100 centavos);
  - **só cifrado** (se a etapa 4 falhar): mostra só os blocos de 16 bytes que mudaram. Isso localiza a região, mas **não permite ler o valor**. Nesse modo, a etapa produz um mapa de regiões, e não campos para o site.
- **Depende de:** 3 (modo cifrado) ou 4 (modo útil).
- **Pronto quando:** `pytest tests/test_diff.py` passa com pares sintéticos. Com um par real de "pegar 1 carta de cigarro", o script aponta um campo (contador +1 ou bit/flag que liga) que aparece nas 2 repetições e não aparece no controle. Esse campo entra em `campos.md` como CONFIRMADO.
- **Depois da etapa 4:** o diff roda no modo descriptografado e pode comparar por seção (`CODE`, `S000`…`S008`). Entre saves seguidos sem ação, só a `CODE` muda. Decodificar o esquema `PSCH` dá nome (hash) e tipo a cada campo, e isso entra no começo desta etapa.
- **Observação:** gastar $1 é o par de calibração mais fácil (valor conhecido, delta exato), mesmo sem dinheiro no site. Ele pode servir só para validar o método no primeiro par.
- **Esforço:** G (cada campo novo ≈ P, mas depende de você jogar) · **Status:** concluída. A parte que não depende do jogo foi concluída em 2026-12-16: leitura tipada do esquema PSO, `diff.py` nos dois modos, protocolo, `campos.md` ainda sem campos e 32 testes novos (123 na suíte). `pytest tests/test_diff.py` passa com pares sintéticos. Sessão 1 jogada e analisada em 2026-12-16: **compêndio de animais CONFIRMADO** (primeiro campo de prioridade da decisão 7) e dinheiro/inventário confirmados como calibração (`docs/campos.md`). Sessão 2: **cartas de cigarro CONFIRMADAS** (cada carta é um item do inventário). Com isso o critério foi atingido, e a etapa foi **concluída em 2026-12-16**. Desafios, lendários e os outros colecionáveis seguem pelo mesmo protocolo, um par por vez (detalhes em [PROGRESSO.md](PROGRESSO.md)).

### Etapa 6 — Exportador `progresso.json`
- **Objetivo:** gerar um JSON estável com tudo o que foi lido, sem inventar nada.
- **Arquivos:** `rdr2save/exportar.py`, `docs/SCHEMA.md`, `schema/progresso.schema.json`, `data/catalogo/*.json`, `tests/test_exportar.py`.
- **Conteúdo do JSON:**
  - `fonte`: arquivo, SHA-1, data e versão do parser;
  - `cabecalho`: dados da etapa 2;
  - `geral`: % e tempo de jogo. Honra e dinheiro podem ser incluídos depois, sem prioridade;
  - categorias como `colecionaveis`, `desafios`, `compendio`, `lendarios`, `missoes`, `estranhos` e `acampamento`, cada item com `id`, `concluido: true|false|null` e `medalha: "ouro"|…|null`.
  - O catálogo de referência (a lista de itens do 100%) vem de `data/catalogo/`, mantido à mão. O save só preenche o estado de cada item. Sem dado, o item fica `null`.
  - **Preparado para tradução (decisão 8):** o JSON guarda só o `id` de cada item. Os nomes ficam em `data/i18n/pt-BR.json`, com a grafia do jogo. Outro idioma vira só mais um arquivo.
- **Depende de:** 2 (mínimo); 5 para qualquer campo além do cabeçalho.
- **Pronto quando:** `python -m rdr2save.exportar samples/…SRDR30015 -o progresso.json` gera um JSON válido contra o schema, e `pytest tests/test_exportar.py` passa. O teste mais importante: com só o cabeçalho disponível, todo campo não lido é `null`, e um campo com valor exige uma entrada CONFIRMADA em `campos.md`.
- **Esforço:** M · **Status:** concluída em 2026-12-16. O JSON valida contra o schema, e `pytest tests/test_exportar.py` passa (21 testes; 145 na suíte). Lidos do save atual: cartas de cigarro, esculturas, ossos, compêndio de animais (só "registrado"), lendários e dinheiro. Desafios têm catálogo, mas ficam `null`; missões, estranhos e acampamento ainda não têm catálogo. Os caminhos dos campos usados pelo exportador foram publicados em `data/campos_pso.json` (decisão de 2026-12-16), então um clone com a chave lê o corpo sem nenhum arquivo local além dela. Detalhes em [PROGRESSO.md](PROGRESSO.md) e `docs/SCHEMA.md`.

### Etapa 7 — Site local
- **Objetivo:** mostrar o checklist de 100% a partir do `progresso.json`.
- **Arquivos:** `server/app.py`, `web/index.html`, `web/app.js`, `web/style.css`, `tests/test_server.py`.
- **Como:**
  - Topo: % total (do título do save), última missão, data do save, autosave sim ou não.
  - Abaixo: seções por categoria, cada uma com barra de progresso. As 4 prioritárias (colecionáveis, desafios, compêndio, lendários) vêm primeiro.
  - Os textos da interface e os nomes dos itens vêm de `data/i18n/`, nada fixo no HTML. Itens `null` aparecem como "não lido do save", em cinza, sem contar como feitos nem como pendentes.
  - Botão "recarregar": copia de novo as amostras da pasta de saves, somente leitura, roda o exportador e atualiza a página.
  - Seletor de qual save usar.
  - Servidor só em `127.0.0.1`.
- **Depende de:** 6.
- **Pronto quando:** `uvicorn server.app:app --host 127.0.0.1` sobe sem erro. `pytest tests/test_server.py` confirma que `GET /api/progresso` devolve 200 com o JSON e que `POST /api/recarregar` atualiza a data de geração. Aberta no navegador e usando só o cabeçalho, a página mostra "39,1%", "Arcádia para Amadores" e as categorias como "não lido do save".
- **Esforço:** M · **Status:** concluída em 2026-12-16. `uvicorn server.app:app --host 127.0.0.1` sobe sem erro; `pytest tests/test_server.py` passa (23 testes; 170 na suíte). No navegador, só com o cabeçalho (`python -m server.app --so-cabecalho`), a página mostra 39,1%, "Arcádia para Amadores" e as categorias como "não lido do save"; com a chave, mostra o que o corpo já lê. Detalhes em [PROGRESSO.md](PROGRESSO.md).

### Ordem e paralelismo
`1 → 2 → 6 → 7` entrega cedo um site funcional só com o cabeçalho. `3 → 4 → 5` corre em paralelo e vai preenchendo campos no exportador sem mudar o site.

---

## Riscos conhecidos
- **Chave no executável:** pode exigir análise do binário. Atualizações do jogo podem mudar o formato, e o `FORMATO.md` registra a versão do jogo de cada amostra.
- **Compressão proprietária (Oodle):** descartada na etapa 4: o corpo não é comprimido.
- **Mudança de chave em atualizações do jogo:** a chave foi achada no build `13773296`. Uma atualização pode trocá-la; nesse caso basta rodar a busca de novo no executável novo.
- **Catálogo do 100%:** os nomes e listas oficiais de missões e desafios precisam ser escritos à mão, em português e com a mesma grafia do jogo. Nenhum dado vem do save até a etapa 5 confirmar.

---

## Roadmap (depois das etapas 1–7)

Itens combinados para o futuro. Nenhum deles entra antes do MVP, mas o desenho atual (catálogo por `id`, i18n, campos mapeados por diferença) já foi pensado para recebê-los.

- **R1 e R5 adiados (decisão de 2026-12-16):** ficam para depois e só voltam se surgir uma fonte que dispense ação no jogo (lista de nomes, dados do jogo ou do trainer), sem novos pares de saves.
- **R1 — Caçador e roupas de pele (pedido reforçado em 2026-12-16):** quais roupas o caçador (Trapper) faz com as peles, o que cada uma exige, quais você já comprou e **quais peles faltam** para cada roupa.
  - **Já temos:** o inventário (quantidade por item) e os nomes das peles comuns (lista pública de ícones: 17 presentes no save). Os lendários caçados também já são lidos.
  - **Falta:** (a) como o save marca uma roupa do caçador comprada, que exige um par de saves (comprar 1 peça); (b) nomes das peles lendárias e perfeitas no inventário (par de saves ou outra fonte); (c) a receita de cada roupa (peles necessárias), escrita à mão no catálogo, em PT-BR e com a nossa redação (regra 5).
- **R5 — Melhorias do acampamento:** quais melhorias do livro-caixa já foram compradas e quais faltam, com o custo. Nenhuma fonte de nomes cobre isso. Precisa de um par de saves (comprar 1 melhoria) e de um catálogo escrito à mão.
- **Cobertura do trainer (verificada em 2026-12-16):** ele dá nomes para os ícones do mapa (esculturas, lendários, ossos, pontos de interesse), os conjuntos de cartas de cigarro, as plantas exóticas e os modelos de animais. **Não** dá nomes para desafios, estado de missões, apanhadores de sonhos, relíquias de família, peles ou melhorias do acampamento. Esses saem por pares de saves (protocolo da etapa 5) ou por outras listas.
- **R2 — Inspetor de missões:**
  - quais missões faltam no capítulo atual;
  - onde encontrar cada uma no mapa;
  - o que é preciso para ela aparecer, quando não for obrigatória;
  - quais o jogador já perdeu (missões que deixam de existir depois de certo ponto).

  Precisa de um catálogo de missões com pré-requisitos e janelas de disponibilidade (dados escritos à mão) e do estado das missões no save (etapa 5).
- **R3 — Tradução:** outro idioma para a interface e o catálogo. Basta um novo arquivo em `data/i18n/`.
- **R4 — Honra e dinheiro:** fáceis de mapear (par "gastar $1"), mas sem prioridade.

---

## Perguntas pendentes

- ~~**Etapa 4, hipótese 1:** testar a chave da fonte HTOS?~~ Ficou desnecessária: a chave foi achada no `RDR2.exe` local (decisão 3), e a chave da fonte pública nunca foi baixada nem usada.
- ~~**Distribuição da chave (regra 5):** publicar a rotina que acha a chave no executável?~~ **Decidido em 2026-12-16: fica só local.** `rdr2save/localizar_chave.py` e `tests/test_localizar_chave.py` continuam fora do git via `.git/info/exclude`. O repositório público tem só o `crypto.py`, que lê a chave de `keys/` e não sabe encontrá-la. A decisão pode ser revista depois; publicar não tem volta.

- ~~**Caminhos dos campos no repositório público (etapa 5):** publicar os hashes do esquema PSO que localizam cada campo?~~ **Decidido em 2026-12-16: publicar (opção a).** Os caminhos dos campos que o exportador usa ficam em `data/campos_pso.json`, versionado. Eles são iguais em todo save do build e não trazem dado pessoal. `test_hashes_do_esquema_nao_aparecem_em_arquivos_versionados` agora aceita hashes do esquema só nesse arquivo. Os outros caminhos (hipóteses, ruído) continuam em `relatorios/campos.local.json`, fora do git. Publicar não tem volta.

As etapas 1–7 (MVP) estão concluídas. Daqui em diante, o trabalho é o roadmap e novos campos: cada par de saves novo (desafios, apanhadores de sonhos, peixes) segue o [PROTOCOLO_DIFF.md](docs/PROTOCOLO_DIFF.md) e aparece no site sem mudar a interface, só o catálogo e o exportador.
