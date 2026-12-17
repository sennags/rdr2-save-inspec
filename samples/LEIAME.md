# samples/

Cópias dos saves usadas no projeto. **Só este arquivo é versionado**: as cópias, o `manifest.json` (tamanho e SHA-1) e o `esperado.json` (títulos completos e SHA-1 usados nos testes) ficam fora do git (regras 2 e 5 do [CLAUDE.md](../CLAUDE.md)).

As cópias são geradas por `python -m rdr2save.copiar_amostras`, que lê a pasta de saves só para leitura. O nome de cada cópia é `AAAA-MM-DD_<nome original>`, com a data de modificação do original.

**Build do jogo:** `13773296` (Steam, PC).

## atual/ — jogada atual (capítulo 2)

Usadas pelo site e pelos testes.

| Slot | Missão (título do save) | % | Capítulo | Data | Observação |
|---|---|---|---|---|---|
| SRDR30000 (+ `.bak`) | Arcádia para Amadores | 38.6 | 2 | 2026-12-08 | manual |
| SRDR30001 (+ `.bak`) | Arcádia para Amadores | 38.6 | 2 | 2026-12-08 | manual, ~3 s depois do 30000 |
| SRDR30015 (+ `.bak`) | Arcádia para Amadores | 39.1 | 2 | 2026-12-10 | salvamento automático |

## outras/ — outras jogadas

Só para testes técnicos (formato, cifra). Não aparecem no site.

| Slot | Missão (título do save) | % | Capítulo | Data | Observação |
|---|---|---|---|---|---|
| SRDR30002 (só `.bak`) | Ajudando um Irmão | 61.5 | não informado | 2026-11-28 | o slot principal não existe |
| SRDR30003 (+ `.bak`) | Veneno Americano | 83.3 | não informado | 2026-12-01 | |
| SRDR30004 (+ `.bak`) | Veneno Americano | 83.3 | não informado | 2026-12-01 | |

Os `.bak` podem ter data diferente do principal; nesse caso a cópia recebe a data do próprio `.bak`.

## pares/ — pares para o método de diferenças (etapa 5)

Saves gerados pelo roteiro de [docs/PROTOCOLO_DIFF.md](../docs/PROTOCOLO_DIFF.md), copiados com `python -m rdr2save.copiar_amostras --slot <slots>`. Cada save entra aqui com o passo do roteiro e a ação que o separa do anterior (data sem horário, regra 5).

### Sessão 1 (2026-12-16, jogada atual, 39.1%)

| Passo | Slot | Ação desde o passo anterior |
|---|---|---|
| P1 | SRDR30002 | — (início, na frente do armazém) |
| P2 | SRDR30005 | controle: andar e esperar, sem ação |
| P3 | SRDR30006 | comprar 1 damasco enlatado ($0,75) |
| P4 | SRDR30007 | comprar mais 1 damasco enlatado ($0,75) |
| (autosave) | SRDR30015 | salvamento automático entre P4 e P5 |
| P5 | SRDR30008 | estudar antilocapra macho (com viagem antes) |
| P6 | SRDR30009 | estudar antilocapra fêmea |

Todos os arquivos estão em `pares/` com o prefixo `2026-12-16_`.

### Sessão 2 (2026-12-16, colecionáveis: cartas de cigarro)

3 saves, e não os 4 do roteiro. Ações relatadas pelo jogador e conferidas nos dados.

| Passo | Slot | Ação desde o passo anterior |
|---|---|---|
| S1 | SRDR30010 | — |
| S2 | SRDR30012 | comprar 1 maço de cigarros de primeira ($5,00), que deu 1 carta de cigarro |
| S3 | SRDR30011 | comprar outro maço ($5,00, mais 1 carta) e 1 reanimador equino ($9,50) |
