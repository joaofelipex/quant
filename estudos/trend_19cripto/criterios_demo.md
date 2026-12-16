# Etapa 1 na demo: critérios fixados antes dos resultados

Escrito em 16/12/2026, quando o robô voltou à configuração do estudo. Nenhuma operação posterior a essa data foi olhada
antes de escrever. **Passar aqui não aprova a estratégia nem libera dinheiro real**: mostra só se o robô faz o que foi
testado, ao custo suposto.

## Janela e configuração

- Início: 16/12/2026 19:31 UTC. Revisão: 18/01/2027. Operações anteriores ao início não entram.
- Demo Kalshi, 19 criptos de `tune.py`, 1 h, canal 55, ER >= 0,5, stop 2 ATR, sem trailing, tamanho por volatilidade
  (o peso do robô: mediana do ATR% das últimas 300 barras), comprado e vendido, sem filtro de fluxo.
- Se algum desses itens mudar no meio, a contagem recomeça.

## Critérios

| # | O que se mede | Como | Passa |
|---|---|---|---|
| 1 | Amostra | operações fechadas em `trades.csv` | >= 50. Com menos, prorroga e não julga. Referência: o histórico dá cerca de 2 por dia |
| 2 | Robô disponível | serviço ativo e arquivo `ANOMALIA` | nenhum período bloqueado ou parado por mais de 24 h; toda trava com causa anotada |
| 3 | Fidelidade do sinal | reprocessar o sinal nas mesmas velas que o robô usa e comparar as entradas | >= 90% das entradas do reprocessamento feitas pelo robô e >= 90% das do robô presentes nele; divergências explicadas (spread, margem, contrato mínimo) |
| 4 | Custo por ida e volta | taxas cobradas + diferença entre o preço executado e o fechamento da vela do sinal (entrada) ou o nível do stop (saída), mediana | <= 45 bps passa; 45 a 55 bps é atenção; acima de 55 bps reprova |
| 5 | Stops | perda de cada operação contra o risco planejado | nenhuma acima de 1,5x sem explicação |

## Preço defeituoso da demo

Operação com preço de execução a mais de 20% do fechamento da vela do mesmo horário é marcada como defeito do livro da
demo. Os resultados saem com e sem ela, e a contagem dessas marcas é informada.

## Informado, mas não decide

Resultado em dólares e em bps, acerto, resultado por ativo e por lado. Em um mês a amostra é pequena demais para
separar ganho de acaso: no histórico o acerto foi de 17%, e o ganho veio de poucas operações grandes.

## Resultado

(preencher na revisão)
