# trend_acoes: o trend_follow da demo nas ações

**Desenho registrado em 16/12/2026, antes de baixar o histórico e de calcular qualquer resultado.**

## Pergunta

A regra que roda na demo em cripto (barras de 1 h, canal 55, ER >= 0,5, stop 2 ATR, sem trailing, tamanho por
volatilidade, comprado e vendido) também ganha nas ações do catálogo da Kalshi, com o custo de lá?

## Dados

- Velas de 1 h (BID) do histórico público da Dukascopy, 2018-01 a 2026-10, só no horário do pregão.
- Desdobramentos corrigidos com as datas e razões do Yahoo. Dividendos não são corrigidos.
- Ações do `QUANT_ASSETS` de 16/12/2026 antes do ajuste; QQQ e SPY ficam de fora (índices já foram testados).
- Ação sem dado na fonte, ou com menos de 3 anos, fica de fora e é listada. Salto entre pregões acima de 35% que sobrar
  depois da correção é listado e conferido à mão antes de olhar o resultado.

## Desenho

- Uma única variante, sem ajustar parâmetros. Peso do tamanho como o robô usa (mediana do ATR% das últimas 300 barras).
- Custo por ida e volta: duas taxas de 12 bps mais o spread mediano de cada ação no pregão, nas últimas duas semanas da
  Kalshi **demo** (a produção não respondeu deste computador).
- Cada ação recebe 1/N do capital, N = ações com dado no dia, sem reinvestir. Retorno diário marcado a mercado.
- Stop pulado por abertura com salto sai no preço de abertura.
- Funding sem histórico: fora da conta principal, com estresse de 5% ao ano sobre o tempo em posição.

## Critério (todos)

1. Líquido total positivo.
2. Sharpe diário >= 0,5 (252 dias).
3. Maioria dos anos positiva.
4. Positivo sem os 5 melhores trades.
5. Positivo com o custo dobrado.
6. Alfa contra a cesta igual-peso das mesmas ações > 0, com t > 2 (Newey-West, 10 defasagens).

Se passar, as ações ainda entram primeiro na demo. Se reprovar, não são ligadas. Escolher as ações que ganharam depois de
ver o resultado não vale como evidência.

## Limites conhecidos

- As ações são as que existem e estão no catálogo hoje, muitas por terem subido: favorece o lado comprado.
- Vender a descoberto e operar fora do pregão podem ser diferentes no perpétuo da Kalshi.

## Informar também

DSR com 64 tentativas, comprado e vendido separados, resultado por ano e por ação, sem custo.


## Resultado (rodado em 17/12/2026) — NAO PASSA (0 de 6 criterios)

Universo final: 81 acoes, 8401 trades, 2018-01-02 a 2026-10-30.

Desvios do desenho, definidos ANTES de ver o resultado:
- 19 acoes fora: 12 sem dado de hora na Dukascopy, ANET com menos de 3 anos, e ADP e BLK com buraco >20 dias na fonte (excluidas por regra, nao por desempenho).
- Primeira passada do download teve meses com erro; refeita ate sobrarem so os buracos acima.
- Salto AMD +38% (06/10/2025) conferido: movimento real, mantido. NFLX 10:1 (17/11/2025) tratado como desdobramento.
- Spread mediano da demo: 2,2 bps; custo por trade ficou em 24,1 bps (taxa 2x12 + spread).

Numeros (regra da demo, as 6 condicoes juntas):
- Total com custo: -21,4% (Sharpe -0,31, queda maxima -31,7%). Sem custo: +5,2% (Sharpe 0,08). Custo dobrado: -47,9%.
- Bruto por trade +5,4 bps contra custo 24,1 bps; acerto 16%.
- So compras: +29,6% (Sharpe 0,83). So vendas: -51,9% (Sharpe -2,90).
- Cesta comprada e mantida: +172,7% (Sharpe 0,98).
- Por ano: positivo em 4 de 9 anos (2020, 2023, 2024, 2025, todos pequenos; os outros 5 negativos) — maioria nao positiva.
- Alfa contra a cesta: -1,7% a.a. (t = -0,63).
- Sem os 5 melhores trades: -35,6%.
- 23 de 81 acoes positivas sozinhas. PSR 0,177; DSR (64 tentativas) 0,000.

Conclusao: a regra de tendencia da demo nao funciona em acoes com esses custos. O lado de venda destroi o resultado; o lado de compra sozinho nao foi pre-registrado e nao serve para aprovar nada (seria escolher depois de ver). Acoes NAO entram na demo.

