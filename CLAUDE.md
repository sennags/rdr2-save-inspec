# CLAUDE.md — rdr2 save inspec

Leitor local de progresso do RDR2 (modo história, PC/Steam): lê **cópias** dos saves, descriptografa, extrai campos e mostra um checklist de 100% num site local. Repositório **público**. Estado atual e roadmap: [PROGRESSO.md](PROGRESSO.md).

## Regras invioláveis

Os números são citados no código e nos docs ("regra 1", "regra 5"); não renumere.

1. **Saves originais são somente leitura.** Todo trabalho usa as cópias de `samples/`. Nada é escrito na pasta `Profiles`, na pasta de saves nem na pasta do jogo. Saves e o `RDR2.exe` só são abertos com `open(..., "rb")`. Toda escrita do pacote passa por `validar_destino` (`rdr2save/copiar_amostras.py`); a guarda estática `test_escrita_so_em_funcoes_protegidas_por_validar_destino` varre `rdr2save/` e `server/`. Apagar ou mexer em slots do jogo fica com o usuário.
2. **Nada sensível é versionado.** Chaves, saves, dumps descriptografados, `progresso.json` real e relatórios ficam fora do git (`.gitignore`). Testes que dependem de amostra ou chave usam `pytest.skip` quando o arquivo não existe.
3. **Só modo história e offline.** Nada de Red Dead Online, servidores da Rockstar ou o processo do jogo (sem injeção, sem leitura de memória). `PRDR3*`, `cloudsavedata.dat`, `Player`, `ProfileSettings`, `cfg.dat` e `KeyMappings` ficam fora do escopo.
4. **Fatos x hipóteses.** Toda descoberta do formato entra em `docs/FORMATO.md`, e todo campo em `docs/campos.md`, marcado **CONFIRMADO** (com teste, comando ou evidência) ou **HIPÓTESE** (com o que falta). O exportador só preenche campos CONFIRMADOS; o resto fica `null` (`tests/test_exportar.py` confere).
5. **Repositório público: nada local ou derivado do jogo é publicado.**
   - Caminhos pessoais, ID do perfil e caminho do jogo só em `config.local.toml` (ignorado); o público é `config.example.toml`.
   - A chave e bytes do executável nunca aparecem em código, testes, docs, issues ou mensagens de commit. Descreva o *método*, nunca o valor. A rotina que acha a chave (`rdr2save/localizar_chave.py`, `tests/test_localizar_chave.py`) fica só local, via `.git/info/exclude`.
   - Bytes do save nunca aparecem em docs versionados: offsets, tamanhos e contagens podem; valores brutos não. Saídas de análise vão para `relatorios/`.
   - Hashes do esquema PSO só em `data/campos_pso.json` (os caminhos que o exportador usa); os demais ficam em `relatorios/campos.local.json`. `test_hashes_do_esquema_nao_aparecem_em_arquivos_versionados` confere.
   - Datas de saves em arquivos versionados só com o dia, sem horário. Valores exatos dos testes ficam em `samples/esperado.json` (ignorado).
   - Nada de mapas, ícones, fontes, imagens ou textos copiados do jogo, de guias ou de wikis. O catálogo é escrito por nós; nomes de itens e missões são permitidos.
   - Commits só com o e-mail noreply do GitHub, configurado neste repositório.
   - O hook (`.githooks/`, `tools/verificar_commit.py`, ativo com `git config core.hooksPath .githooks`) recusa arquivos proibidos, termos pessoais e a chave. Nunca use `--no-verify`.
   - Publicar não tem volta: decisões de publicar algo novo derivado do jogo são do usuário.

## Estrutura

```
rdr2save/            pacote Python
  copiar_amostras.py   cópia somente leitura para samples/ (--listar, --slot); validar_destino
  header.py            título em texto plano (missão, %, data, autosave)
  analise.py           análise sem chave (entropia, blocos, checksum 0x10C, joaat)
  crypto.py            AES-256-ECB com a chave de keys/; contêiner RSAV
  pso.py               leitura tipada do PSO (PMAP, PSCH, PSIN)
  diff.py              diff de pares de saves (sinal, repetição, controle, --familia)
  exportar.py          progresso.json a partir do catálogo e dos campos CONFIRMADOS
server/app.py        FastAPI, só 127.0.0.1 (TrustedHost); rotas /api/saves, /api/progresso, /api/recarregar, /api/i18n
web/                 index.html, app.js, style.css (sem framework; nenhum texto fixo no HTML)
data/catalogo/       lista do 100% por categoria, escrita à mão (id + nome interno, sem hashes)
data/i18n/pt-BR.json nomes exibidos e textos da interface
data/campos_pso.json caminhos PSO publicados dos campos usados pelo exportador
schema/              JSON Schema do progresso.json
docs/                FORMATO.md, campos.md, SCHEMA.md, PROTOCOLO_DIFF.md
tests/               pytest; pso_sintetico.py gera saves sintéticos
tools/, .githooks/   hook de privacidade
fora do git:         samples/ (exceto LEIAME.md), keys/, dumps/, relatorios/, progresso.json, config.local.toml
```

## Comandos

Windows, Python 3.12 em `.venv` (o `python` do sistema é 3.10: use sempre `.venv\Scripts\python`).

```powershell
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m pytest                                   # ~1 min; 1 teste pulado sem RDR2_TESTAR_EXE=1
.venv\Scripts\python -m rdr2save.copiar_amostras [--listar | --slot SRDR3000X ...]
.venv\Scripts\python -m rdr2save.header <save>
.venv\Scripts\python -m rdr2save.crypto <save> [--dump dumps\]
.venv\Scripts\python -m rdr2save.diff A B [--repeticao C D] [--controle E F] [--familia]
.venv\Scripts\python -m rdr2save.exportar <save> [-o progresso.json] [--so-cabecalho]
.venv\Scripts\python -m server.app [--porta 8000] [--so-cabecalho]
```

O `conftest.py` fotografa a pasta de saves e o executável no início e no fim da suíte e falha se algo mudar. Se o jogo salvar durante os testes, rode de novo com o jogo fechado.

## Onde registrar as descobertas

| O quê | Onde |
|---|---|
| Estrutura do arquivo, cifra, PSO (fatos x hipóteses) | `docs/FORMATO.md` |
| Campo associado a uma ação do jogo (id, seção, tipo, status, evidência) | `docs/campos.md` |
| Caminho PSO de um campo que o exportador passa a usar | `data/campos_pso.json` (outros: `relatorios/campos.local.json`) |
| Formato do `progresso.json` | `docs/SCHEMA.md` + `schema/progresso.schema.json` |
| Roteiro para o usuário gerar pares no jogo | `docs/PROTOCOLO_DIFF.md` |
| Saves copiados e de que momento são (sem horário) | `samples/LEIAME.md` |
| Estado do projeto, limitações e roadmap | `PROGRESSO.md` |

## Convenções

- Código, docs, mensagens de commit e nomes de variáveis em português.
- Campo novo: par de saves pelo protocolo → `diff` → linha em `campos.md` → só então catálogo, `campos_pso.json` e exportador, com teste. Itens do catálogo são achados pelo joaat do nome interno, calculado na hora; o catálogo não guarda hashes.
- Quando uma ação no jogo for necessária, pare e dê ao usuário o passo a passo exato (como no `PROTOCOLO_DIFF.md`).
- CLIs imprimem só contagens, offsets e tamanhos, nunca bytes do save ou a chave.
- Antes de commitar, rode a suíte; o hook roda sozinho no commit.
