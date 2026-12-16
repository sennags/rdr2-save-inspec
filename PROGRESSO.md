# PROGRESSO

Registro do andamento das etapas do [PLANO.md](PLANO.md). Uma entrada por sessão de trabalho: data, etapa, o que foi feito, evidência (comando ou teste) e próximo passo.

| Etapa | Status | Última atualização |
|---|---|---|
| 1 — Estrutura, `.gitignore` e cópia das amostras | concluída (falta só o remoto público, que aguarda autorização) | 2026-12-16 |
| 2 — Parser do cabeçalho | pendente | — |
| 3 — Análise estrutural | pendente | — |
| 4 — Spike de descriptografia | pendente | — |
| 5 — Mapeamento por diferença | pendente | — |
| 6 — Exportador | pendente | — |
| 7 — Site local | pendente | — |

## Registro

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

- **Remoto público no GitHub não foi criado.** Criar o repositório público e enviar o código é uma publicação, e fica para quando você confirmar. Por enquanto o repositório existe só localmente.
- O hook foi versionado em `.githooks/` com `core.hooksPath`, em vez de um arquivo solto em `.git/hooks/`. Assim ele entra no repositório e qualquer clone pode ativá-lo. Também foi acrescentado um hook `commit-msg`, porque a regra 5 proíbe os termos pessoais nas mensagens de commit.
- Além dos termos do plano (usuário do Windows e ID do perfil), o hook também recusa a pasta do jogo, que vem do caminho do executável.
- Entraram no `.gitignore` itens que o plano não listava: `*.egg-info/`, gerado pelo `pip install -e`.
- `.gitattributes` com `eol=lf`, para que os hooks não quebrem com CRLF no Windows.
- Quando o mesmo slot é copiado de novo no mesmo dia com conteúdo diferente, a cópia nova recebe o sufixo `_2`, e a antiga é preservada. Uma cópia idêntica não é duplicada.
- O `esperado.json` só ganha entradas novas e nunca reescreve as existentes, para que os valores esperados dos testes não acompanhem uma mudança silenciosa.
- O `copiar_amostras` lê o título bruto (UTF-16LE em `0x04`) só para preencher o `esperado.json`. O parser de verdade é a etapa 2.
- Ressalva: se o jogo salvar enquanto a suíte roda, a guarda do `conftest.py` acusa mudança na pasta de saves. Nesse caso, rode de novo com o jogo fechado.

**O que ficou para depois**

- Criar o remoto público e fazer o `push` (aguarda sua confirmação).
- Etapa 2 (parser do cabeçalho); a etapa 3 pode correr em paralelo.
