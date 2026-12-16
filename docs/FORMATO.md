# FORMATO — saves do RDR2 (modo história, PC/Steam)

Fatos e hipóteses sobre o formato dos arquivos `SRDR3*`. Cada item é marcado como **CONFIRMADO** (com a evidência) ou **HIPÓTESE** (com o que falta). Sem bytes do save, chaves ou trechos do executável (regra 5 do [PLANO.md](../PLANO.md)).

Build do jogo das amostras: `13773296` (Steam).

## Cabeçalho

| Item | Status | Evidência |
|---|---|---|
| `0x00–0x03` contém o marcador `00 00 00 04` | **CONFIRMADO** nas 11 amostras | `pytest tests/test_header.py::test_amostras_titulo_bate_com_esperado` (o parser recusa arquivos sem o marcador) |
| Em `0x04` há um título UTF-16LE terminado em `00 00`, dentro da região até `0x104` | **CONFIRMADO** nas 11 amostras | mesmo teste: o título lido é igual ao registrado em `samples/esperado.json` |
| O título segue `[(Salvamento Automático) ]<missão> (<NN.N>%) - MM/DD/AA HH:MM:SS` | **CONFIRMADO** nas 11 amostras (jogo em PT-BR) | o teste remonta o título a partir dos campos interpretados e compara com o bruto |
| A data está em ordem **mês/dia/ano**, com ano de 2 dígitos e hora em 24 h | **CONFIRMADO** | a data do título bate com a data de modificação de cada arquivo (`samples/LEIAME.md`); há horários acima de 12 |
| O `%` do título é o percentual de conclusão do jogo | **HIPÓTESE** forte | coincide com o progresso exibido no menu; falta conferir em jogo com um save de % conhecido |
| A missão do título é a última missão concluída (e não a próxima) | **HIPÓTESE** | falta conferir em jogo |
| O horário é o horário local do PC no momento do save | **HIPÓTESE** | bate com o mtime local; não há fuso no título |
| O prefixo do autosave e o formato da data mudam conforme o idioma do jogo | **HIPÓTESE** | só há amostras em PT-BR. Título fora do padrão não gera erro: campos `null`, título bruto preservado (teste `test_sintetico_fora_do_padrao`) |

Implementação: `rdr2save/header.py` (`python -m rdr2save.header <save>`).

## Região `0x100`

Os 16 bytes de `0x100` a `0x10F` ficam fora da cifra. Todos os campos são big-endian.

| Offset | Campo | Status | Evidência |
|---|---|---|---|
| `0x100–0x103` | zeros (fim da área de 256 bytes do título, `0x04–0x103`) | **CONFIRMADO** nas 11 amostras | `tests/test_analise.py::test_amostras_regiao_100` |
| `0x104–0x107` | `u32` BE: data do save em segundos Unix | **CONFIRMADO** nas 11 amostras | convertido para horário local, fica entre 46 e 55 s **antes** da data do título em todas as amostras; entre `30000` e `30001` a diferença é igual à dos títulos (3 s) e entre `30003` e `30004` também (5 s). `test_amostras_regiao_100` e `test_par_30000_30001` |
| — | a defasagem de ~50 s vem de outro relógio (ex.: hora de rede ou do início da gravação) | **HIPÓTESE** | o título bate com a data de modificação do arquivo (`.bak`) com menos de 1 s de erro; o campo `0x104` não. Falta um save com o relógio do PC conhecido |
| `0x108–0x10B` | `u32` BE sempre zero | **CONFIRMADO** nas 11 amostras (valor); significado **HIPÓTESE** (reservado, ou parte alta de uma data de 64 bits) | `test_amostras_regiao_100` |
| `0x10C–0x10F` | `u32` BE: checksum Jenkins *one-at-a-time* (joaat) encadeado: joaat do marcador `0x00–0x03` com as palavras de 32 bits invertidas, finalizado; esse estado é a semente do joaat dos 8 bytes `0x104–0x10B`, também com as palavras invertidas, finalizado. Bytes somados como `char` com sinal | **CONFIRMADO** nas 11 amostras | `analise.checksum_cabecalho` reproduz o valor em 11/11 (`test_amostras_regiao_100`, coluna "Checksum 0x10C ok" de `relatorios/indice.md`). O método vem da fonte pública HTOS (abaixo); a implementação é nossa |
| — | o título **não** entra no checksum | **CONFIRMADO** | `test_checksum_depende_so_do_marcador_e_do_timestamp` (sintético) e o próprio cálculo acima, que não lê o título |

## Corpo cifrado

| Item | Status | Evidência |
|---|---|---|
| O corpo vai de `0x110` até o fim do arquivo e o tamanho total é múltiplo de 16 | **CONFIRMADO** nas 11 amostras | `test_amostras_regiao_100` |
| Não há texto legível nem tags ASCII no corpo; a entropia do corpo inteiro fica entre 7,68 e 7,72 bits/byte | **CONFIRMADO** nas 6 amostras distintas | `relatorios/mapa_*.md`, seção Geral |
| A entropia abaixo de 8 vem só de blocos cifrados repetidos: 45–46,5% dos blocos do corpo são cópias de outro bloco do mesmo arquivo; nas janelas de 64 KB sem repetição a entropia chega a 7,997 | **CONFIRMADO** | `relatorios/mapa_*.md`, seções "Blocos repetidos" e "Mapa por 64 KB" |
| O bloco mais frequente (rótulo **R1**, o "bloco Z") aparece de 8.355 a 10.965 vezes por arquivo, espalhado pelo corpo todo, com sequências de até 483 blocos | **CONFIRMADO** | idem, tabela de blocos repetidos |
| O bloco Z é a cifra de 16 bytes zero | **HIPÓTESE** forte | é o bloco mais comum, aparece em sequências longas e é o mesmo em todas as amostras. Confirmação na etapa 4 (texto plano conhecido) |
| Na jogada atual (`30000`, `30001`, `30015`) o segundo bloco mais frequente (**R2**, o "bloco P") forma uma sequência de **exatamente 4.096 blocos (64 KiB)**, terminando em `0x11010` (`30000`/`30001`) e `0x11020` (`30015`). Nas outras jogadas o mesmo bloco aparece só 345–390 vezes, em sequências de até 14 | **CONFIRMADO** | `relatorios/mapa_*.md` (coluna "Maior sequência") |
| O bloco P é um buffer de 64 KiB preenchido com um valor constante (preenchimento ou área reservada) | **HIPÓTESE** | o tamanho exato de 64 KiB sugere um buffer fixo; falta o texto plano |
| O primeiro bloco do corpo (`0x110`) é igual entre saves **do mesmo tamanho** e diferente entre saves de tamanhos diferentes | **CONFIRMADO** nas 6 amostras distintas | relatórios `diff_*.md` ("primeiro bloco do corpo igual") |
| O primeiro bloco de texto plano começa com a marca `RSAV` e traz um campo que depende do tamanho dos dados | **HIPÓTESE** | a marca vem da fonte pública HTOS; a dependência do tamanho é a explicação mais simples para o item anterior. Confirmação na etapa 4 |
| Não há área vazia no fim do arquivo (a fonte HTOS menciona espaço vazio no fim de autosaves) | **CONFIRMADO** nas 6 amostras, inclusive o autosave `30015`: o último bloco não é zero literal e não forma sequência com o penúltimo | `test_amostras_corpo_sem_tags_e_sem_cauda_vazia` |
| As tags `RSAV`, `CHKS` e `PSIN` não aparecem em claro no corpo | **CONFIRMADO** nas 6 amostras | idem |
| O último bloco do arquivo também aparece em outros pontos do corpo (9 vezes no `30000`) | **CONFIRMADO** no `30000`; significado **HIPÓTESE** (preenchimento final ou rodapé que se repete no fim de cada seção) | observado ao escrever o teste acima; confirmar na etapa 4 |

## Evidências de ECB

O corpo se comporta como uma cifra de bloco de 128 bits determinística, aplicada bloco a bloco a partir de um offset múltiplo de 16 (ECB ou equivalente), com a mesma chave em todos os saves.

| Item | Status | Evidência |
|---|---|---|
| Todo bloco repetido está em offset múltiplo de 16 | **CONFIRMADO** nas 6 amostras distintas | `test_amostras_blocos_repetidos_alinhados` |
| Não existe repetição fora do alinhamento: nenhuma janela de 16 bytes em offset `16·i + k` (k = 4…12) se repete sem que o par de blocos alinhados que a contém também se repita | **CONFIRMADO**: 0 casos em cada uma das 6 amostras | `analise.repeticoes_desalinhadas` (`test_amostras_blocos_repetidos_alinhados`). O teste sintético `test_texto_com_repeticao_desalinhada_e_detectado` mostra que o método acusa repetições desalinhadas quando elas existem. Com k = 1–3 ou 13–15 aparecem coincidências esperadas ao acaso (1 em 256 por par vizinho), por isso ficam fora |
| A mesma chave vale para todos os saves, sem IV ou sal por arquivo | **CONFIRMADO** | 324 blocos cifrados se repetem em **todas** as 6 amostras distintas, inclusive de jogadas diferentes (`relatorios/indice.md`; `test_amostras_compartilham_blocos_repetidos`). Uma coincidência ao acaso de 128 bits é impossível na prática |
| Saves gravados em sequência mudam pouco: `30000` × `30001` (3 s): 1.974 de 49.337 blocos (4,0%); `30003` × `30004` (5 s): 1.369 de 48.899 (2,8%) | **CONFIRMADO** | `relatorios/diff_SRDR30000_x_SRDR30001.md` e `diff_SRDR30003_x_SRDR30004.md`; `test_par_30000_30001` |
| Mudar dados no meio desloca o resto por blocos inteiros: entre `30000` e `30015` (tamanhos diferentes, +90 blocos), 75,7% dos blocos de `30000` reaparecem em `30015`, em trechos deslocados por números inteiros de blocos | **CONFIRMADO** | `relatorios/diff_SRDR30000_x_SRDR30015.md` (alinhamento por âncoras); `test_par_30000_30015_conserva_blocos_deslocados`. Se o texto plano deslocasse por um número de bytes que não fosse múltiplo de 16, nenhum bloco depois do ponto de mudança se repetiria |
| O texto plano é organizado em seções cujos tamanhos são múltiplos de 16 (preenchimento por seção) | **HIPÓTESE** | é a explicação mais simples do item anterior; confirmar na etapa 4 |
| A cifra é AES-256 em modo ECB | **HIPÓTESE** forte | tudo acima é compatível; a fonte HTOS diz AES-ECB com chave de 32 bytes. Só a etapa 4 confirma (bloco Z → 16 zeros) |

## Mapa de mudanças (sem descriptografar)

| Item | Status | Evidência |
|---|---|---|
| `30000` × `30001`: o corpo não muda até `0x1067F` (os primeiros ~64 KiB, onde fica o bloco P); as mudanças começam em `0x10680` e se espalham em 105 regiões até perto do fim | **CONFIRMADO** | `relatorios/diff_SRDR30000_x_SRDR30001.md` |
| `30003` × `30004`: a primeira mudança no corpo já aparece em `0x1F0` | **CONFIRMADO** | `relatorios/diff_SRDR30003_x_SRDR30004.md` |
| Nas duas comparações também mudam um bloco do título (onde está o horário: `0x60` em `30000` × `30001`, `0x50` em `30003` × `30004`), o bloco `0x100` (data em `0x104` e checksum em `0x10C`) e mais nada antes do corpo | **CONFIRMADO** | idem |
| Parte das mudanças entre saves seguidos é ruído (tempo de jogo, posição, relógio do jogo) e não progresso | **HIPÓTESE** | sem ação do jogador entre os saves, quase todo o diff deve ser ruído; o par de controle da etapa 5 mede isso |

Esse mapa só localiza **onde** os blocos mudam. Ler **o que** mudou exige descriptografar (etapa 4).

Implementação: `rdr2save/analise.py`. Reproduzir: `python -m rdr2save.analise samples/` (gera `relatorios/`, ignorado pelo git) e `pytest tests/test_analise.py`.

## Fontes públicas consultadas (2026-12-16)

Só consulta de páginas e de código-fonte. Nenhum binário foi baixado e nenhuma chave foi copiada ou usada.

- **HTOS** (`github.com/hzhreal/HTOS`, licença GPL-3.0), arquivo `data/crypto/rstar_crypt.py`. É a fonte mais técnica encontrada. Para o RDR2 no PC, ela descreve:
  - corpo cifrado com AES em modo ECB a partir de `0x110`, com uma chave de 32 bytes para PC (a página traz a chave; ela **não** foi copiada nem usada nesta etapa);
  - marca `RSAV` no início do texto plano, em `0x110` (no PS4, `0x120`);
  - o checksum de `0x10C`, que **confirmamos** acima;
  - depois da descriptografia, blocos terminados por um rodapé `CHKS` de `0x14` bytes, com o tamanho dos dados e um joaat deles (com semente fixa). Isso fica como **HIPÓTESE** para a etapa 4;
  - nenhuma menção a compressão.
  
  A página de documentação gerada sobre o projeto (deepwiki) recusou o acesso automático (HTTP 429). O código foi lido direto no GitHub.
- **saveeditor.app** (página do editor comercial de RDR2): diz que os saves são arquivos RAGE cifrados com AES e com blocos com checksum. É material de divulgação, sem detalhes verificáveis.
- **Editor de saves do XB36Hazard** (listado no Nexus Mods): editor fechado, distribuído como executável. Não foi usado nem baixado.
- Não foi encontrada documentação pública do formato do GTA V para PC além do mesmo código do HTOS (marca `PSIN` em `0x108`).

## Hipóteses levadas para a etapa 4

1. A chave AES-256 (32 bytes) é a mesma da fonte pública e está no `RDR2.exe`. Validação: o bloco Z vira 16 zeros.
2. O texto plano começa com `RSAV` em `0x110`.
3. Os dados se dividem em blocos com rodapé `CHKS` (`0x14` bytes: marca, tamanho do rodapé, tamanho dos dados, joaat).
4. Não há compressão (a fonte não menciona e o corpo tem regiões de blocos repetidos longas demais para dados comprimidos).
