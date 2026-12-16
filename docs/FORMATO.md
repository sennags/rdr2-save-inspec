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

Próximas seções (etapa 3): Região `0x100`, Corpo cifrado, Evidências de ECB, Fontes públicas consultadas.
