# rdr2 save inspec

Leitor local de progresso do Red Dead Redemption 2 (modo história, PC). Lê **cópias** dos arquivos de save, extrai o que for possível e mostra num site local em estilo checklist de 100%.

Plano e regras: [PLANO.md](PLANO.md). Andamento: [PROGRESSO.md](PROGRESSO.md).

## Princípios

- Os saves originais nunca são alterados: tudo trabalha sobre cópias em `samples/`.
- Nada do jogo (saves, chaves, trechos do executável, dados derivados) entra no repositório.
- Só modo história e offline.

## Preparação (Windows)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
copy config.example.toml config.local.toml   # depois ajuste os caminhos
git config core.hooksPath .githooks          # ativa o hook de privacidade
```

## Copiar as amostras

```powershell
.venv\Scripts\python -m rdr2save.copiar_amostras
```

Copia os slots configurados (com os `.bak`) para `samples/atual/` e `samples/outras/`, preserva a data do arquivo e registra tamanho e SHA-1 em `samples/manifest.json`. A pasta de saves é aberta só para leitura.

## Descriptografar um save (etapa 4)

```powershell
.venv\Scripts\python -m rdr2save.crypto samples\atual\<data>_SRDR30015 --dump dumps\
```

Precisa da chave em `keys/rdr2_pc.key` (fora do git). A chave nunca é publicada: ela vem do `RDR2.exe` de quem usa (veja a etapa 4 no [PLANO.md](PLANO.md)). O comando confere a chave pelo bloco de zeros do próprio save, imprime a estrutura (seções e blocos, sem bytes do save) e grava o texto plano em `dumps/`, também fora do git.

## Testes

```powershell
.venv\Scripts\python -m pytest
```

Testes que dependem das amostras ou do `config.local.toml` são pulados quando eles não existem.
