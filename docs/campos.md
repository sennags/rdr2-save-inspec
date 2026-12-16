# Campos mapeados (etapa 5)

Tabela de campos do save associados a ações do jogo pelo método de diferenças ([PROTOCOLO_DIFF.md](PROTOCOLO_DIFF.md)). Só entra aqui um campo com evidência. Um campo **CONFIRMADO** precisa aparecer no par principal **e** na repetição (pelo mesmo caminho, ou pela mesma família com `--familia`), e não aparecer no controle. O exportador da etapa 6 só preenche no `progresso.json` os campos CONFIRMADOS desta tabela. Os outros ficam `null`.

Cada campo é identificado pela **seção** e pelo **caminho** no esquema PSO: os hashes das estruturas e dos membros, da raiz até o campo (formato em `rdr2save/pso.py`). Publicar ou não esses caminhos é uma decisão pendente (PLANO.md, "Perguntas pendentes"). Até lá, os caminhos ficam só no arquivo local `relatorios/campos.local.json`, ignorado pelo git, e esta tabela descreve os campos sem hashes.

Sessão 1 (2026-12-16): saves P1–P6 em `samples/pares/` (veja `samples/LEIAME.md`). Ações: comprar 2 latas de damasco enlatado a $0,75 cada (P2→P3, P3→P4); estudar antilocapra macho (P4→P5) e fêmea (P5→P6). Controle: P1→P2.

Sessão 2 (2026-12-16): 3 saves (S1–S3). S1→S2: comprar 1 maço de cigarros de primeira ($5,00), que veio com 1 carta de cigarro. S2→S3: comprar outro maço ($5,00, mais 1 carta) e 1 reanimador equino ($9,50). Controle: o da sessão 1 (P1→P2).

| id | Significado | Seção | Onde (sem hashes) | Tipo | Status | Evidência (pares) |
|---|---|---|---|---|---|---|
| `dinheiro_inventario` | dinheiro do jogador | `CODE` | lista do inventário (747 registros no P6: id do item, quantidade e outros 4 membros); o registro do dinheiro é achado pelo id do item | `u64`, centavos | **CONFIRMADO**: −75 em P2→P3 e em P3→P4, sem mudança no controle, e o valor do P6 é o que o jogo mostra na tela (conferido pelo jogador em 2026-12-16). Na sessão 2 caiu de novo, −500 e −1.450, igual às compras registradas na `S003` (abaixo) | saldo − 75 − 75 |
| `dinheiro_estatistica` | outro valor que cai junto com o dinheiro | `CODE` | lista de estatísticas por hash (2.682 registros) | `s32` | **Não é o dinheiro da tela** (o valor da tela no P6 é o do inventário, e este campo é diferente). Também cai 75 nas duas compras e fica sempre a uma distância constante de `dinheiro_inventario` (em `30000`, P1 e P6); o significado é **HIPÓTESE** | −75 e −75 |
| `inventario_quantidade` | quantidade de cada item do inventário | `CODE` | mesma lista; um item novo ganha um registro | `u64` | **CONFIRMADO**: o damasco aparece como registro novo com 1 e vai a 2 | P2→P3, P3→P4 |
| `total_gasto` | dois contadores acumulados de gasto | `CODE` | lista de estatísticas, 2 registros | `u32`, centavos | **CONFIRMADO** que sobem +75 a cada compra; o significado exato de cada um é **HIPÓTESE** | P2→P3, P3→P4 |
| `gasto_acumulado_s003` | dois valores acumulados que sobem com gastos | `S003` | estrutura de script, 2 membros vizinhos | `s32`, centavos | **HIPÓTESE** forte para o 1º: subiu +500 (1 maço, $5,00) e +1.450 (maço + reanimador, $14,50), igual à queda do dinheiro. O 2º subiu +350 e +1.450 (significado desconhecido). Nenhum dos dois mudou na sessão 1 (compras de $0,75) | sessão 2: S1→S2, S2→S3 |
| `cartas_de_cigarro` | cartas de cigarro possuídas | `CODE` | lista do inventário: **cada carta é um item próprio** (id por hash), com quantidade 1 | `u64` | **CONFIRMADO**: a carta de cada maço entra como registro novo com quantidade 1, nos 2 pares (`--familia`), e não aparece no controle. Para saber **qual** carta é cada id, falta uma tabela id → nome (etapa 6) | sessão 2: S1→S2 (carta 1), S2→S3 (carta 2) |
| `cigarros` | maços/cigarros | `CODE` | lista do inventário, 1 item | `u64` | **CONFIRMADO**: +10 por maço comprado (4 → 14 → 24) | sessão 2 |
| `reanimador_equino` | reanimadores equinos | `CODE` | lista do inventário, 1 item | `u64` | **CONFIRMADO**: 2 → 3 na compra (S2→S3) | sessão 2 |
| `itens_comprados` | contador de itens comprados | `CODE` | lista de estatísticas, 1 registro | `s32` | **HIPÓTESE**: +1 em S1→S2 (1 maço) e +2 em S2→S3 (maço + reanimador) | sessão 2 |
| `lendarios` | animais lendários no compêndio | `CODE` | mesma lista do compêndio, registros 162 a 177. Id = joaat de `cmpndm_legendary_<animal>`, calculado sem par de saves; 15 de 16 nomes resolvidos (falta o 166, provavelmente o bisão Tatanka) | `bool` ×2 | **CONFIRMADO** (caçado ou não): o 2º `bool` está ligado exatamente nos 12 lendários que o jogador caçou e desligado nos 4 que não caçou (jacaré, puma, antilocapra e o 166). Os registros foram identificados pelo nome (joaat). Os 2 `bool` são o "estudado" e o "registrado" do compêndio (linha abaixo): alce e lobo foram caçados sem estudo e têm só o registrado | identificação por nome e relato do jogador, 2026-12-16 |
| `icones_mapa` | ícones do mapa: uma lista de **ativos** (343 no save atual) e outra de **inativos** (1.347) | `CODE` | uma estrutura com 2 listas de `u32`; cada valor é o joaat do nome do ícone (`MAP_*`). Os nomes vêm das strings do trainer instalado, lidas só localmente | `u32` | **CONFIRMADO** pelos dois casos abaixo | 2026-12-16 |
| `esculturas_rupestres` | as 10 esculturas rupestres | `CODE` | ícone de cada escultura (00 a 09) na lista de ativos = encontrada | — | **CONFIRMADO**: as 10 estão ativas no save atual, e você disse que pegou todas; nos saves da outra jogada as 10 estão inativas | relato do jogador |
| `lendarios_mapa` | lendário caçado (ícone riscado no mapa) | `CODE` | ícone "riscado" (`_CROSS`) do lendário na lista de ativos = caçado; só o ícone normal ativo = revelado no mapa | — | **CONFIRMADO**: os 12 caçados têm o ícone riscado ativo, e os 4 restantes estão inativos. Bate com o compêndio (`lendarios`). Na outra jogada: urso e castor riscados; coiote, alce-canadense e raposa só revelados | relato do jogador |
| `ossos_dinossauro` | ossos de dinossauro | `CODE` | ícone de cada osso na lista de ativos = encontrado? | — | **CONFIRMADO** pelo relato do jogador: ele pegou todos os ossos disponíveis para o Arthur, e o save atual tem 21 ativos. Os 8 inativos (29 com nome) seriam os do epílogo, o que é **HIPÓTESE** (falta um save do epílogo) | relato do jogador |
| `compendio_animais` | entradas de animais do compêndio | `CODE` | lista de 178 registros: id do animal e 2 `bool`. O id é o joaat de `cmpndm_<nome>` (ex.: `cmpndm_bajapronghorn` é o registro 109), então o catálogo da etapa 6 pode ser montado por nome | `bool` | **CONFIRMADO**: estudar um animal novo liga os 2 `bool` do registro dele; antilocapra macho e fêmea são 2 registros vizinhos. Nenhum desses registros muda no controle. Significado dos 2 `bool`: o 2º é **registrado** (caçado, esfolado ou estudado) e o 1º é **estudado**. **HIPÓTESE** forte: em 4 saves, o 1º nunca aparece ligado sem o 2º, e os lendários caçados sem estudo têm só o 2º (no save atual: 99 com os dois, 8 só com o 2º, 71 com nenhum) | P4→P5 e P5→P6, `--familia` |

## Ruído de fundo (pares sem ação)

Medido com `python -m rdr2save.diff`. Estes campos mudam sem ação do jogador e são descontados pelo controle.

| Par | Intervalo | Campos mudados na `CODE` | Bytes fora de campo | Seções `S` |
|---|---|---|---|---|
| `30000` × `30001` | 3 s | 295 | 1.911 | nenhuma mudança |
| `30003` × `30004` | 5 s | 14 | 1.603 | nenhuma mudança |

Ruído que o controle parado não cobre: deslocamentos longos (coordenadas na `S000` e em listas da `CODE`) e listas que andam uma posição a cada save (histórico recente). Na sessão 1, eles respondem pela maior parte dos 235 campos de sinal do par do compêndio.
