# samples/

Cópias dos saves usadas no projeto. **Só este arquivo é versionado**: as cópias, o `manifest.json` (tamanho e SHA-1) e o `esperado.json` (títulos completos e SHA-1 usados nos testes) ficam fora do git (regras 2 e 5 do [PLANO.md](../PLANO.md)).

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

## Pares para o método de diferenças (etapa 5)

Nenhum ainda. Cada par novo entra aqui com a ação que separa A de B.
