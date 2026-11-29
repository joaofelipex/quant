# trend_multimercado: o trend_follow fora das criptos

**Situacao: reprovado (29/11/2026).** Desenho registrado em 28/11/2026, antes de baixar os dados; o resultado esta no
fim. Reproduzir: `python multimercado.py baixar` e depois `python multimercado.py`.

## Pergunta

A configuracao que roda na demo em cripto (barras de 1 h, canal 55, ER >= 0,5, stop 2 ATR, sem trailing, tamanho por
volatilidade, comprado e vendido) tambem ganha em metais, indices e cambio, com o custo da Kalshi?

## Dados

- Velas horarias (BID) do historico publico da Dukascopy (`datafeed.dukascopy.com`), 2015-01 a 2026-10.
- Mercados do catalogo da Kalshi com equivalente na fonte: cambio (AUDUSD, EURCHF, EURUSD, GBPUSD, USDCAD, USDJPY),
  indices (US500, USTECH100, US2000, GERMANY, CHINA) e metais (GOLD, SILVER, PLATINUM, PALLADIUM, COPPER, ALUMINUM).
- Mercado sem dado na fonte, ou com menos de 3 anos, fica de fora e e listado no resultado.

## Desenho

- Uma unica variante, sem ajustar parametros.
- Custo por ida e volta: duas taxas a mercado (0,72 bps metais e indices; 1,8 bps cambio) mais o spread mediano de cada
  mercado na Kalshi, lido da API publica antes de rodar.
- Cada mercado recebe 1/N do capital, N = mercados com dado no dia, sem reinvestir.
- Funding da Kalshi nesses mercados nao tem historico: fica fora da conta principal, com um estresse de 5% ao ano
  cobrado do tempo em posicao.

## Criterio

Passa se: (1) liquido total positivo; (2) Sharpe diario >= 0,5; (3) maioria dos anos positiva; (4) positivo sem os 5
melhores trades; (5) positivo com o custo dobrado. Informar tambem DSR, resultado por classe, por ano, e a correlacao
diaria com a carteira de cripto.

## Desvios do desenho

- O spread nao foi lido da API na hora: e a mediana do bid/ask horario ja baixado (`dados/raw/kalshi_h1/`).
- Cambio, GERMANY e CHINA estao inativos na Kalshi de producao (sem cotacao). Neles foi usado o spread da demo. Essa
  escolha foi feita depois de uma primeira rodada incompleta (esses mercados sem custo); o retorno sem custo ja era
  negativo, entao ela nao muda o veredito. A tabela so com os mercados de producao vai junto.
- Meses sem dado na fonte ficam como buraco na serie (quase todos antes do inicio de cada mercado; um mes em GOLD e um
  em GERMANY no meio). ALUMINUM ficou fora: nenhum mes baixado.

## Resultado

16 mercados, 2015-01 a 2026-10, 6236 trades. Por trade: bruto -0,9 bps, custo 6,7 bps, acerto 17%.

| Carteira (16 mercados) | Retorno somado | Sharpe | Maior queda |
|---|---|---|---|
| Com custo | -31,6% | -0,80 | -31,6% |
| Sem custo | -2,9% | -0,07 | -11,9% |
| Custo dobrado | -60,3% | -1,52 | -60,3% |
| Funding de 5% ao ano | -59,9% | -1,57 | -59,9% |

| Classe | Com custo | Sharpe | Bruto por trade |
|---|---|---|---|
| Cambio | -40,3% | -1,69 | -0,6 bps |
| Indices | -31,8% | -0,45 | -0,2 bps |
| Metais | -14,1% | -0,12 | -2,2 bps |

So os 8 mercados com cotacao na producao (US500, USTECH100, US2000, GOLD, SILVER, PLATINUM, PALLADIUM, COPPER): com
custo -1,7% (Sharpe -0,02); sem custo +12,7% (0,16); custo dobrado -16,2% (-0,21).

Positivos sozinhos, com o capital inteiro no mercado: SILVER +50%, US500 +34%, GOLD +31%, USTECH100 +26%,
US2000 +15%. Os outros 11 perdem. Escolher esses cinco depois de ver o resultado nao vale como evidencia.

Ano positivo: 1 de 12 (2020). Meses negativos: 94 de 142. Bootstrap P(media <= 0) = 99%. DSR com 64 tentativas: 0,000.

Correlacao com a carteira de cripto (2020-2026): diaria +0,05, mensal -0,04. Meio a meio, a queda cai de -49% para
-26% e o Sharpe vai de 0,76 para 0,71: o que reduz a queda e usar metade do capital em cripto, ja que a outra metade
perde.

## Veredito

**Reprovado** nos cinco criterios. A configuracao que roda em cripto nao se transfere para metais, indices e cambio:
nao ha ganho nem antes do custo. Nao ligar esses mercados no robo com essa regra.
