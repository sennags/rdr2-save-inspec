# FORMATO — saves do RDR2 (modo história, PC/Steam)

Fatos e hipóteses sobre o formato dos arquivos `SRDR3*`. Cada item é marcado como **CONFIRMADO** (com a evidência) ou **HIPÓTESE** (com o que falta). Sem bytes do save, chaves ou trechos do executável (regra 5 do [CLAUDE.md](../CLAUDE.md)).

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
| O bloco Z é a cifra de 16 bytes zero | **CONFIRMADO** (etapa 4) | descriptografado, vira 16 bytes `00` nas 6 amostras distintas: `tests/test_crypto.py::test_bloco_z_vira_16_zeros` |
| Na jogada atual (`30000`, `30001`, `30015`) o segundo bloco mais frequente (**R2**, o "bloco P") forma uma sequência de **exatamente 4.096 blocos (64 KiB)**, terminando em `0x11010` (`30000`/`30001`) e `0x11020` (`30015`). Nas outras jogadas o mesmo bloco aparece só 345–390 vezes, em sequências de até 14 | **CONFIRMADO** | `relatorios/mapa_*.md` (coluna "Maior sequência") |
| O bloco P é um buffer de 64 KiB preenchido com um valor constante | **CONFIRMADO** (etapa 4): são 65.536 bytes `FF` no `PSIN` da seção `CODE`, a `0x2E0` do início do `PSIN`, nas 3 amostras da jogada atual; nas amostras das outras jogadas não há sequência de `FF` desse tamanho. O significado (vetor ainda não usado, iniciado com −1?) é **HIPÓTESE** | `test_bloco_p_vira_preenchimento_ff`; seção "Texto plano" abaixo |
| O primeiro bloco do corpo (`0x110`) é igual entre saves **do mesmo tamanho** e diferente entre saves de tamanhos diferentes | **CONFIRMADO** nas 6 amostras distintas | relatórios `diff_*.md` ("primeiro bloco do corpo igual") |
| O primeiro bloco de texto plano começa com a marca `RSAV` e traz um campo que depende do tamanho dos dados | **CONFIRMADO** (etapa 4): o bloco tem a marca, a versão, o offset e o **tamanho** da seção `CODE` | `test_amostras_estrutura_rsav_completa`; seção "Texto plano" abaixo |
| Não há área vazia no fim do arquivo (a fonte HTOS menciona espaço vazio no fim de autosaves) | **CONFIRMADO** nas 6 amostras, inclusive o autosave `30015`: o último bloco não é zero literal e não forma sequência com o penúltimo | `test_amostras_corpo_sem_tags_e_sem_cauda_vazia` |
| As tags `RSAV`, `CHKS` e `PSIN` não aparecem em claro no corpo | **CONFIRMADO** nas 6 amostras | idem |
| O último bloco do arquivo também aparece em outros pontos do corpo (9 vezes no `30000`) | **CONFIRMADO**, e explicado na etapa 4: é a marca de fim `ENDS` (mais 12 zeros), que fecha cada uma das 9 seções `S000`–`S008` | seção "Texto plano" abaixo |

## Evidências de ECB

O corpo se comporta como uma cifra de bloco de 128 bits determinística, aplicada bloco a bloco a partir de um offset múltiplo de 16 (ECB ou equivalente), com a mesma chave em todos os saves.

| Item | Status | Evidência |
|---|---|---|
| Todo bloco repetido está em offset múltiplo de 16 | **CONFIRMADO** nas 6 amostras distintas | `test_amostras_blocos_repetidos_alinhados` |
| Não existe repetição fora do alinhamento: nenhuma janela de 16 bytes em offset `16·i + k` (k = 4…12) se repete sem que o par de blocos alinhados que a contém também se repita | **CONFIRMADO**: 0 casos em cada uma das 6 amostras | `analise.repeticoes_desalinhadas` (`test_amostras_blocos_repetidos_alinhados`). O teste sintético `test_texto_com_repeticao_desalinhada_e_detectado` mostra que o método acusa repetições desalinhadas quando elas existem. Com k = 1–3 ou 13–15 aparecem coincidências esperadas ao acaso (1 em 256 por par vizinho), por isso ficam fora |
| A mesma chave vale para todos os saves, sem IV ou sal por arquivo | **CONFIRMADO** | 324 blocos cifrados se repetem em **todas** as 6 amostras distintas, inclusive de jogadas diferentes (`relatorios/indice.md`; `test_amostras_compartilham_blocos_repetidos`). Uma coincidência ao acaso de 128 bits é impossível na prática |
| Saves gravados em sequência mudam pouco: `30000` × `30001` (3 s): 1.974 de 49.337 blocos (4,0%); `30003` × `30004` (5 s): 1.369 de 48.899 (2,8%) | **CONFIRMADO** | `relatorios/diff_SRDR30000_x_SRDR30001.md` e `diff_SRDR30003_x_SRDR30004.md`; `test_par_30000_30001` |
| Mudar dados no meio desloca o resto por blocos inteiros: entre `30000` e `30015` (tamanhos diferentes, +90 blocos), 75,7% dos blocos de `30000` reaparecem em `30015`, em trechos deslocados por números inteiros de blocos | **CONFIRMADO** | `relatorios/diff_SRDR30000_x_SRDR30015.md` (alinhamento por âncoras); `test_par_30000_30015_conserva_blocos_deslocados`. Se o texto plano deslocasse por um número de bytes que não fosse múltiplo de 16, nenhum bloco depois do ponto de mudança se repetiria |
| O texto plano é organizado em seções cujos tamanhos são múltiplos de 16 (preenchimento por seção) | **CONFIRMADO** (etapa 4) | cada seção é completada com bytes `0x70` até múltiplo de 16 (`crypto.verificar_estrutura`, `test_amostras_estrutura_rsav_completa`) |
| A cifra é AES-256 em modo ECB | **CONFIRMADO** (etapa 4) | uma chave de 32 bytes descriptografa o corpo das 11 amostras: bloco Z → 16 zeros, `RSAV` em `0x110` e contêiner completo (seção "Spike") |

## Mapa de mudanças (sem descriptografar)

| Item | Status | Evidência |
|---|---|---|
| `30000` × `30001`: o corpo não muda até `0x1067F` (os primeiros ~64 KiB, onde fica o bloco P); as mudanças começam em `0x10680` e se espalham em 105 regiões até perto do fim | **CONFIRMADO** | `relatorios/diff_SRDR30000_x_SRDR30001.md` |
| `30003` × `30004`: a primeira mudança no corpo já aparece em `0x1F0` | **CONFIRMADO** | `relatorios/diff_SRDR30003_x_SRDR30004.md` |
| Nas duas comparações também mudam um bloco do título (onde está o horário: `0x60` em `30000` × `30001`, `0x50` em `30003` × `30004`), o bloco `0x100` (data em `0x104` e checksum em `0x10C`) e mais nada antes do corpo | **CONFIRMADO** | idem |
| Parte das mudanças entre saves seguidos é ruído (tempo de jogo, posição, relógio do jogo) e não progresso | **HIPÓTESE** | sem ação do jogador entre os saves, quase todo o diff deve ser ruído; o par de controle da etapa 5 mede isso |

Esse mapa só localiza **onde** os blocos mudam. Com o corpo em claro (etapa 4), as mesmas comparações mostram que só a seção `CODE` muda entre saves seguidos (seção "Texto plano").

Implementação: `rdr2save/analise.py`. Reproduzir: `python -m rdr2save.analise samples/` (gera `relatorios/`, ignorado pelo git) e `pytest tests/test_analise.py`.

## Fontes públicas consultadas (2026-12-16)

Só consulta de páginas e de código-fonte. Nenhum binário foi baixado e nenhuma chave foi copiada ou usada. Na etapa 4 a chave foi obtida do `RDR2.exe` local (decisão 3), e a chave da fonte pública **nunca** foi baixada nem testada.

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

## Spike (etapa 4, 2026-12-16)

Resultado: **sucesso**, em uma sessão e bem abaixo do limite de 8 h. O corpo foi descriptografado e não há compressão.

| Hipótese | Resultado | Evidência |
|---|---|---|
| 1. Usar a chave da fonte pública (HTOS) | **Não testada**: a autorização estava pendente e ficou desnecessária | — |
| 2. AES-ECB com chave fixa de 32 bytes, validada pelo bloco Z | **CONFIRMADO** | `test_bloco_z_vira_16_zeros` (6 amostras distintas) |
| 3. A chave está no `RDR2.exe` | **CONFIRMADO**: existe **uma única** janela de 32 bytes nas seções de dados do executável (build `13773296`) que cifra 16 zeros no bloco Z. A busca lê o executável só em `"rb"` e leva cerca de 25 s | localizador local (abaixo); teste opcional `test_exe_real_tem_uma_unica_candidata` (`RDR2_TESTAR_EXE=1`) |
| 4. Depois de descriptografar: tags e compressão | **CONFIRMADO**: marca `RSAV`, tabela de seções e, em cada seção, um contêiner PSO (`PSIN`, `PMAP`, `PSCH`, `PSIG`, `CHKS`). **Sem compressão**: entropia de 4,1–4,5 bits/byte no corpo e de no máximo 5,61 em cada `PSIN`; centenas de strings ASCII legíveis (1.038 com 6 ou mais caracteres no `30015`) | `test_amostras_texto_plano_com_entropia_de_dados`; `python -m rdr2save.crypto <save>` |
| 5. Checksum dos blocos `CHKS` | Só documentado (não recalculamos, porque nunca escrevemos saves). O campo de tamanho coberto foi conferido; o hash de 32 bits não foi verificado | `crypto.verificar_estrutura` |

**Método da chave** (sem publicar a chave nem trechos do executável, regra 5): o bloco Z é o bloco mais frequente do corpo de qualquer save. Cada janela de 32 bytes das seções `.data`, `.rdata` e `_RDATA` do PE é testada como chave AES-256. A chave certa cifra 16 bytes zero exatamente no bloco Z, e uma coincidência ao acaso tem chance de 2⁻¹²⁸. Antes de gravar, a candidata ainda precisa produzir `RSAV` em `0x110`. A chave fica em `keys/rdr2_pc.key`, ignorado pelo git, e o hook de commit recusa qualquer arquivo ou mensagem que contenha a chave (bruta, em hex ou em base64). A rotina de busca existe só localmente, fora do repositório público (decidido em 2026-12-16; regra 5 do [CLAUDE.md](../CLAUDE.md)).

Implementação publicada: `rdr2save/crypto.py` (carrega a chave de `keys/`, valida pelo bloco Z, descriptografa, confere o contêiner e grava o dump em `dumps/`). Reproduzir: `python -m rdr2save.crypto samples/atual/<data>_SRDR30015 --dump dumps/` e `pytest tests/test_crypto.py`.

## Texto plano (contêiner RSAV)

Offsets absolutos no arquivo. O corpo em claro começa em `0x110`. Os campos do `RSAV` são **little-endian**; os blocos PSO usam **big-endian**.

| Item | Status | Evidência |
|---|---|---|
| `0x110`: marca `RSAV`; `0x114`: `u32` versão = 3; `0x118`: offset da seção `CODE` (relativo a `0x110`); `0x11C`: tamanho do bloco PSO da `CODE`; `0x120`: `u32` número de seções `S` (9) | **CONFIRMADO** nas 11 amostras | `test_amostras_estrutura_rsav_completa` |
| `0x124`: tabela com uma entrada de 16 bytes por seção `S`: hash de 32 bits, zero, offset (relativo a `0x110`) e tamanho do bloco PSO. Depois da tabela, zeros até a seção `CODE` (em `0x1C0` em todas as amostras) | **CONFIRMADO** nas 11 amostras | idem; `crypto.ler_rsav` |
| O hash de cada entrada é o de uma estrutura do esquema (`PSCH`) da própria seção | **CONFIRMADO** que o hash aparece no índice do `PSCH` da seção em 45 de 45 seções `S` (5 saves distintos × 9). Na etapa 5: é a estrutura intermediária entre a raiz e os dados, e não a raiz (seção "Esquema PSO") | verificação pontual feita na etapa 4 (comando no PROGRESSO.md) |
| Cada seção é: marca de 16 bytes (`CODE` ou `S000`…`S008`, seguida de 12 zeros), bloco PSO do tamanho da tabela e marca de fim de 16 bytes (`ENDC` na `CODE`, `ENDS` nas outras). As seções são contíguas, e a última marca termina exatamente no fim do arquivo | **CONFIRMADO** nas 11 amostras | `crypto.verificar_estrutura` |
| Cada bloco PSO é a cadeia `PSIN`, `PMAP`, `PSCH`, `PSIG`, `CHKS`, cada um com tag de 4 bytes e tamanho `u32` BE que inclui o cabeçalho; depois do `CHKS`, preenchimento com `0x70` até múltiplo de 16 | **CONFIRMADO** nas 11 amostras | idem |
| O `PSIN` começa com 8 bytes `0x70` depois da tag e do tamanho | **CONFIRMADO** nas 11 amostras | `crypto.verificar_estrutura` (`test_amostras_estrutura_rsav_completa`) |
| O rodapé `CHKS` tem 0x14 bytes: tag, tamanho (0x14), tamanho coberto (do início do `PSIN` até o fim do `CHKS`) e um hash de 32 bits, mais 4 bytes de uso desconhecido | **CONFIRMADO** (tamanho coberto); o hash ser um joaat com semente fixa é **HIPÓTESE** (fonte HTOS; não verificado, não é necessário) | `crypto.verificar_estrutura` |
| O formato é o PSO da RAGE (o mesmo dos arquivos `.ymt` do GTA V): `PSIN` são os dados, `PMAP` o mapa de blocos, `PSCH` o esquema (estruturas e membros por hash) e `PSIG` uma assinatura | **CONFIRMADO** na etapa 5 para `PSIN`, `PMAP` e `PSCH`: o layout foi decodificado e lê todas as seções das 6 amostras distintas sem nenhum aviso (seção "Esquema PSO"). O `PSIG` ser uma assinatura continua **HIPÓTESE** (não é lido) | `tests/test_pso.py` |
| Tamanhos no `30015`: `CODE` 379.456 bytes (`PSIN` 353.016); `S000` 144.240; `S001` 52.832; `S002` 36.848; `S003` 35.536; `S004` 17.936; `S005` 27.072; `S006` 7.824; `S007` 42.464; `S008` 45.856 | **CONFIRMADO** | `python -m rdr2save.crypto samples/atual/<data>_SRDR30015` |
| O esquema (`PSCH`) de cada seção `S` é idêntico nas 5 amostras distintas com arquivo principal, inclusive de jogadas diferentes; o da `CODE` varia (3 versões diferentes) | **CONFIRMADO** | comparação feita na etapa 4 (PROGRESSO.md) |
| Entre saves seguidos, **só a seção `CODE` muda**: `30000` × `30001` (3 s), 5.614 bytes diferentes no `PSIN` da `CODE` e nenhum nas seções `S`; `30003` × `30004` (5 s), 3.161 bytes, também só na `CODE` | **CONFIRMADO** | `test_par_30000_30001_texto_plano_muda_pouco`; comparação da etapa 4 |
| A `CODE` guarda o estado dos scripts (variáveis globais: progresso de missões, contadores, relógio), e as seções `S` guardam dados mais estáveis | **HIPÓTESE** | só o padrão de mudanças acima; os pares da etapa 5 vão dizer |

## Hipóteses levadas para a etapa 5

1. ~~Decodificar o `PSCH` e o `PMAP` permite ler o `PSIN` como campos tipados.~~ **CONFIRMADO** (seção "Esquema PSO").
2. O progresso (colecionáveis, desafios, compêndio, lendários) está na `CODE` ou em uma das seções `S`. Os pares de saves com uma única ação dizem em qual seção e em qual campo. **Em parte respondida** pela sessão 1 (2026-12-16): o compêndio de animais, o dinheiro e o inventário (e, na sessão 2, as cartas de cigarro, que são itens do inventário) estão na **`CODE`**, em listas com um registro por item, identificado por hash (detalhes em [campos.md](campos.md)). Logo, "progresso só nas seções `S`" é falso. Desafios, lendários e os outros colecionáveis (ossos, apanhadores de sonhos, esculturas) continuam em aberto.
3. O buffer de 64 KiB de `FF` da `CODE`, presente só na jogada atual (capítulo 2), muda conforme o jogo avança. **Em aberto.** Na leitura tipada, ele é lido como dois arrays de 32.768 `u8`.

## Esquema PSO (etapa 5)

Layout interno dos blocos `PMAP`, `PSCH` e `PSIN` de cada seção. Todos os campos são **big-endian**. Os offsets de `PMAP` e `PSCH` são relativos ao início do próprio bloco (a tag). Nenhum hash do esquema aparece aqui (regra 5). Os únicos valores citados são as constantes do próprio formato.

| Item | Status | Evidência |
|---|---|---|
| `PMAP`: tag, tamanho, `u32` índice do bloco raiz (começa em 1), `u32` zero, `u16` número de blocos, 6 bytes `0x70`; depois, uma entrada de 16 bytes por bloco: hash do tipo, offset no `PSIN` (a partir da tag), `u32` zero e tamanho | **CONFIRMADO** nas 6 amostras distintas (10 seções cada) | `pso.ler_pso`; `test_amostras_todas_as_secoes_sem_avisos` |
| O hash de um bloco é o de uma estrutura do esquema; valores abaixo de `0x100` são arrays de um tipo escalar (o número do tipo, tabela abaixo); `0x100` é o bloco de pares de um mapa | **CONFIRMADO** | todo bloco é alcançado a partir da raiz e lido com o tipo do `PMAP` (`test_amostras_todo_bloco_e_alcancado_a_partir_da_raiz`) |
| Cada seção `S` tem 3 blocos. A raiz é sempre o bloco 3, uma estrutura de 8 bytes com um único ponteiro para uma estrutura intermediária, também de 8 bytes. Essa estrutura aponta para o bloco de dados. A intermediária e os dados ocupam os blocos 1 e 2, em ordem variável. O hash da tabela `RSAV` é o da estrutura intermediária | **CONFIRMADO** nas 54 seções `S` das 6 amostras distintas | percurso a partir da raiz (verificação pontual com `pso.ler_pso`). Corrige a hipótese "estrutura raiz" da seção "Texto plano": é a intermediária |
| `PSCH`: `u32` número de elementos; índice de 8 bytes por elemento (hash, offset); em cada offset, uma estrutura ou um enum, conforme os 8 bits altos da 1ª palavra (0 = estrutura, 1 = enum) | **CONFIRMADO** | `pso.ler_esquema` |
| Estrutura: `u32` (contagem de membros nos 16 bits baixos), `u32` tamanho, `u32` zero; depois, 12 bytes por membro: hash, tipo (`u8`), subtipo (`u8`), offset (`u16`) e `ref` (`u32`) | **CONFIRMADO** | nenhum campo lido se sobrepõe a outro nas 6 amostras (`test_amostras_campos_sem_sobreposicao_e_caminhos_unicos`) |
| Os 2 bits altos do subtipo estendem o offset (`offset + (subtipo >> 6) · 0x10000`); o subtipo real são os 6 bits baixos | **CONFIRMADO**. Só a estrutura de dados da `S000` (96.528 bytes, a única acima de 64 KiB) usa isso: 50 dos membros. Com essa leitura, eles ocupam exatamente o trecho livre `0x114F8`–`0x17910` (25.624 bytes) da estrutura. Sem ela, 11 campos se sobrepõem | `test_bits_altos_do_subtipo_estendem_o_offset` (sintético); `test_amostras_bits_altos_do_subtipo_so_na_s000` |
| Enum: `u32` (contagem nos 24 bits baixos), 8 bytes de uso desconhecido, pares de 8 bytes (hash do nome, valor `s32`) | **CONFIRMADO** (layout); os 8 bytes são **HIPÓTESE** | 8 enums na `CODE`, nenhum nas `S` |
| Membros de hash `0x100` não são campos: descrevem o elemento de um array ou mapa, e o `ref` do array aponta para eles pelo índice | **CONFIRMADO** | percurso sem avisos |
| Ponteiro (8 bytes, duas palavras): 1ª palavra = índice do bloco nos 12 bits baixos e os 12 bits baixos do offset nos bits 20–31; 2ª palavra = o resto do offset deslocado 12 bits à esquerda. Índice 0 ou `0xFFF` = nulo | **CONFIRMADO** | todo ponteiro das 6 amostras cai dentro de um bloco existente; os offsets acima de 4 KiB só batem somando a 2ª palavra (`test_ponteiro_usa_as_duas_palavras`) |
| Arrays (tipo 13): subtipo 0 = ponteiro + `u16` contagem em +8 (16 bytes); subtipo 5 = ponteiro + `u32` contagem em +8; subtipos 1 e 4 = array fixo dentro da estrutura, com a contagem em `ref >> 16`. O elemento é o membro de índice `ref & 0xFFFF` | **CONFIRMADO** (leitura sem sobreposição e sem avisos); a diferença entre os subtipos 1 e 4 é **HIPÓTESE** | idem |
| Mapas (tipo 16): 24 bytes, ponteiro em +8 e `u16` contagem em +16; os pares ficam num bloco de hash `0x100` | **HIPÓTESE** forte: só há 1 mapa não vazio nas amostras (2 pares) | `test_campos_sinteticos_com_tipos_e_valores` (sintético) |
| Tipos escalares e tamanhos: 0 `bool` (1), 1 `s8`, 2 `u8`, 3 `s16`, 4 `u16`, 5 `s32`, 6 `u32`, 7 `f32`, 8 vetor de 2 `f32` (8), 9 e 10 vetores de 3 e 4 `f32` (16), 20 e 21 vetores alinhados (16), 14 enum (4 bytes no subtipo 1), 15 flags, 31 e 32 inteiros de 64 bits | **CONFIRMADO** (tamanhos, pelo espaço entre membros e pela ausência de sobreposição). Os significados seguem o PSO do GTA V e são **HIPÓTESE** para 31 (`u64`?) e 32 (`s64`?) | `pso.NOMES_TIPO` |
| Tipos 19 e 36 ocupam 16 bytes | **CONFIRMADO** (tamanho); significado **HIPÓTESE** (lidos como 4 `f32`) | 6 e 97 ocorrências na `CODE` |
| Strings (tipo 11): subtipo 0 = `char[N]` com N em `ref >> 16`; subtipos 7, 8 e 11 = hash de 32 bits | **CONFIRMADO** (tamanhos); não há ponteiros de string nas amostras | idem |
| Os ids de **itens e modelos** guardados como valor (inventário, listas de animais) são o joaat do nome interno do jogo, sem distinguir maiúsculas | **CONFIRMADO** (2026-12-16): os 3 itens identificados por pares batem com o joaat do nome interno (o dinheiro, o reanimador equino e o damasco enlatado), e 10 nomes de modelo de animal aparecem numa lista de animais da `CODE`. Com uma lista de nomes internos, qualquer item vira um hash calculável, sem par de saves. Nenhum hash é publicado aqui (regra 5) | verificação pontual com a função joaat de `analise.py` |
| Não há tabela de nomes (`STRF`/`STRS`): estruturas e membros só têm hash. Ser o joaat do nome é **HIPÓTESE** | **CONFIRMADO** (ausência) | `ORDEM_PSO` das 11 amostras |
| Nas seções `S`, cada valor `s32` ou `f32` ocupa 8 bytes (valor nos 4 primeiros), e os arrays aparecem expandidos como membros de estrutura. Só há `s32`, `f32`, `char[N]` e estruturas | **CONFIRMADO** | contagem por tipo (tabela abaixo). Serem variáveis de script salvas é **HIPÓTESE** |
| Os 8 primeiros bytes de muitas estruturas da `CODE` ficam fora de qualquer campo e variam entre saves. Parecem endereços de memória do processo | **HIPÓTESE** | o diff mostra esses bytes como "fora de campo"; ficam fora do sinal por padrão |

Leitura tipada do `30015` (as outras amostras têm números parecidos):

| Seção | Blocos | Estruturas | Enums | Campos | Tipos mais comuns |
|---|---|---|---|---|---|
| `CODE` | 94 | 104 | 8 | 130.339 | `u8` 80.599 (inclui os 64 KiB de `FF`), hash 17.647, `u32` 12.381, `s32` 3.649, `bool` 3.452 |
| `S000` | 3 | 214 | 0 | 11.518 | `s32` 10.508, `f32` 946, `char[N]` 64 |
| `S001`–`S008` | 3 cada | 5–19 | 0 | 768–5.397 | quase só `s32` (`f32` em `S002` e `S008`) |

**Ruído e progresso** (`python -m rdr2save.diff`; campos mudados, sem os bytes fora de campo):

| Par | O que separa os saves | `CODE` | Seções `S` |
|---|---|---|---|
| `30000` × `30001` | nada (3 s) | 295 campos (+1.911 bytes fora de campo) | 0 |
| `30003` × `30004` | nada (5 s) | 14 campos (+1.603 bytes fora de campo) | 0 |
| `30000` × `30015` | 2 dias de jogo, 38,6% → 39,1% | 11.610 | `S000` 501, `S001` 3, `S002` 88, `S003` 1, `S004` 5, `S005` 2, `S006` 0, `S007` 633, `S008` 159 |

Conclusão (**CONFIRMADO** nos dois pares sem ação): sem progresso, nenhum campo das seções `S` muda. Uma ação que mexe numa seção `S` aparece sem ruído de fundo. A `CODE` muda sempre, por isso um par de controle é obrigatório (`test_amostras_saves_seguidos_so_mudam_a_code`).

Implementação: `rdr2save/pso.py` (leitura) e `rdr2save/diff.py` (comparação). Reproduzir: `pytest tests/test_pso.py tests/test_diff.py` e `python -m rdr2save.diff samples/atual/<data>_SRDR30000 samples/atual/<data>_SRDR30001`.
