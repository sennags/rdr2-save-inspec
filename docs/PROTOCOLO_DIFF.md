# PROTOCOLO_DIFF — gerar pares de saves no jogo (etapa 5)

Roteiro para descobrir qual campo do save guarda cada tipo de progresso. A ideia: salvar, fazer **uma única** ação e salvar de novo. O que mudou entre os dois saves (descontado o ruído) é o campo dessa ação.

O que já se sabe (`docs/FORMATO.md`, seção "Esquema PSO"):

- O save tem 10 seções: `CODE` e `S000`…`S008`. Entre dois saves sem ação, só a `CODE` muda: tempo de jogo, posição e relógio. As seções `S` só mudam quando há progresso.
- Por isso todo roteiro tem um **controle**: um par salvo sem ação nenhuma, que mostra o ruído.
- E toda ação é feita **duas vezes** (repetição): o campo certo muda nas duas.

## Regras gerais

1. **Use só espaços de save vazios.** Não salve por cima dos saves "Arcádia para Amadores" (jogada atual) nem dos "Veneno Americano" e "Ajudando um Irmão". Eles já têm cópia em `samples/`, mas é melhor deixá-los como estão.
2. **Uma ação por par.** Entre dois saves seguidos, faça só a ação do passo. Não pegue itens, não compre nada, não colete plantas, não lute e não aceite missões além do que o passo pede.
3. **Salve logo depois da ação**, sem esperar nem andar além do necessário. Se um passo exigir deslocamento (ir até o animal, por exemplo), tudo bem: o controle e a repetição separam o deslocamento da ação.
4. **Anote** o que aconteceu em cada passo: o preço pago, o nome do animal, se apareceu alguma notificação. Use a tabela no fim de cada sessão.
5. Se acontecer algo fora do roteiro (salvamento automático, missão iniciada, ataque, honra mudando), não precisa recomeçar: só anote em que passo foi.
6. **Como salvar manualmente:** abra o menu de pausa (`Esc`) e use a opção de **salvar jogo** do modo história. Escolha um espaço **vazio**. Se a opção estiver bloqueada (procurado, em missão ou em combate), resolva isso antes de começar o roteiro.

Não é preciso rodar nada no PC durante o jogo. Os comandos ficam para o fim (seção "Depois de jogar").

---

## Sessão 1 — calibração (dinheiro) e compêndio

Duração: uns 15 minutos. Gera **6 saves** (P1 a P6) em 6 espaços vazios.

**Preparação:** carregue o save mais recente da jogada atual. Vá a uma cidade com armazém geral (Valentine serve, no capítulo 2) e leve alguns dólares. Confira que não está procurado nem em missão. Escolha um item **barato** do armazém (uma lata de comida, por exemplo). A sessão vai comprá-lo duas vezes.

| Passo | O que fazer | Depois, salve em um espaço vazio como |
|---|---|---|
| 1 | Pare do lado de fora do armazém e não faça nada. | **P1** |
| 2 | **Controle:** ande uns 10 passos, espere uns 30 segundos parado e volte para perto da porta. Não compre nem pegue nada. | **P2** |
| 3 | **Dinheiro 1:** entre, compre **uma** unidade do item barato e saia. Anote o preço exato (ex.: $0,85). | **P3** |
| 4 | **Dinheiro 2:** entre de novo, compre **mais uma** unidade do mesmo item e saia. Anote o preço. | **P4** |
| 5 | **Compêndio 1:** ache um animal que **ainda não está no seu compêndio** (pode ser um pássaro ou um animal pequeno perto da cidade). Mire nele e use **Estudar** (a tecla aparece na tela), sem atirar. Confira a notificação de compêndio atualizado. Anote o animal. | **P5** |
| 6 | **Compêndio 2:** estude **outro** animal novo, do mesmo jeito. Anote o animal. | **P6** |

O que cada par mede:

| Par | Mede |
|---|---|
| P1 → P2 | ruído (controle: tempo, posição, relógio) |
| P2 → P3 e P3 → P4 | dinheiro (o delta deve ser o preço, provavelmente em centavos) e o item no inventário |
| P4 → P5 e P5 → P6 | compêndio (animal estudado) |

**Anotações da sessão 1** (preencha e me mande):

| Passo | Anotação |
|---|---|
| 3 | preço: |
| 4 | preço: |
| 5 | animal: |
| 6 | animal: |
| — | algo fora do roteiro? |

---

## Sessões seguintes (prioridade da decisão 7)

Mesmo formato: um save antes, a ação, um save depois, mais uma repetição. A sessão 1 já mediu o ruído; repita o controle (passo 2) só se a sessão for num lugar muito diferente.

**Lição da sessão 1:** viajar entre os passos gera muito ruído (coordenadas, listas de histórico), que o controle parado não desconta. Na sessão 2, faça o controle **depois de uma viagem parecida** com a que separa os passos, ou faça os dois passos perto um do outro.

**Sessão 2 — colecionáveis.** Use um colecionável que você já sabe onde está: carta de cigarro, osso de dinossauro, apanhador de sonhos ou escultura rupestre. Os dois exemplos da repetição precisam ser do **mesmo tipo**.

| Passo | O que fazer | Salve como |
|---|---|---|
| 1 | Chegue perto do colecionável, sem pegá-lo. | **C1** |
| 2 | Pegue o colecionável (ou interaja com ele, no caso da escultura). | **C2** |
| 3 | Vá até o segundo colecionável do mesmo tipo, sem pegar nada no caminho. | **C3** |
| 4 | Pegue o segundo. | **C4** |

**Sessão 3 — desafios.** Escolha um desafio cuja próxima etapa seja rápida (Caçador de Recompensas, Explorador ou outro). Salve logo antes de completar a etapa e logo depois de ver a notificação de etapa concluída. Para a repetição, complete a etapa seguinte do mesmo desafio ou uma etapa de outro.

**Sessão 4 — lendários.** Salve antes de abater um animal ou peixe lendário e salve logo depois. Aqui não há repetição fácil; o par único já ajuda, porque o controle da sessão 1 mostra o ruído.

---

## Depois de jogar

Me avise quantas sessões fez e mande as anotações. Eu rodo os comandos abaixo; se quiser, você também pode rodá-los.

1. Ver quais arquivos cada save criou (só leitura, nada é copiado):

   ```powershell
   .venv\Scripts\python -m rdr2save.copiar_amostras --listar
   ```

   Use o **horário do título** (a última coluna) para saber a ordem. A data do arquivo pode ser a mesma para todos, porque o jogo regrava os arquivos juntos (aconteceu na sessão 1). Um salvamento automático no meio aparece como `SRDR30015`.

2. Copiar esses slots para `samples/pares/` (ignorado pelo git), por exemplo:

   ```powershell
   .venv\Scripts\python -m rdr2save.copiar_amostras --slot SRDR30005 SRDR30006 SRDR30007 SRDR30008 SRDR30009 SRDR30010
   ```

3. Rodar o diff de cada ação, com repetição e controle:

   ```powershell
   .venv\Scripts\python -m rdr2save.diff samples\pares\<P2> samples\pares\<P3> --repeticao samples\pares\<P3> samples\pares\<P4> --controle samples\pares\<P1> samples\pares\<P2> --delta -85
   ```

   (`--delta` é o preço em centavos, negativo; o dinheiro está em centavos, confirmado na sessão 1. Para o compêndio, troque os pares, tire o `--delta` e acrescente `--familia`: cada animal é um registro diferente da mesma lista.)

4. O resultado vai para `relatorios/` (ignorado pelo git). Cada campo confirmado entra em [campos.md](campos.md).

## Como o diff decide

- **Sinal** = campos que mudam no par principal **e** em todas as repetições, **e não** mudam no controle.
- Bytes que mudam fora de qualquer campo (preenchimento, cabeçalhos de estrutura) ficam fora do sinal. Eles mudam a cada save. `--soltos` os inclui.
- Com `--familia`, as repetições casam pelo campo sem o índice de array: o animal 1 e o animal 2 são registros diferentes da mesma lista.
- Com `--delta N`, os campos numéricos que mudaram exatamente N aparecem primeiro, marcados.
- A dica de cada campo diz se ele é um contador (`+1`), uma flag (`liga`) ou bits que ligaram (`liga bit 3`).
