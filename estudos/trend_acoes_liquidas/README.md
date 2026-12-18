# trend_acoes_liquidas: tendência só comprada nas ações líquidas

**Desenho pré-registrado em 18/12/2026, antes de calcular qualquer número deste estudo.** Vem do item E de
[`plano_estrategias/PLANO.md`](../plano_estrategias/PLANO.md). Só estudo offline; nada vai para o robô nem para a VM.
Reaproveita os dados e o código de [`trend_acoes`](../trend_acoes/README.md) (Dukascopy 1 h, desdobramentos do Yahoo,
spread da demo da Kalshi).

## Configuração congelada (uma variante, nenhum ajuste)

- Regra da demo: 1 h, canal 55, ER >= 0,5, stop 2 ATR, sem trailing, tamanho por volatilidade (mediana de 300 barras).
- **Só comprado:** são usados os trades de compra da simulação comprado-e-vendido. É uma aproximação do robô com
  `QUANT_DIRECTION=long` (o sinal de venda fecha a compra, mas não abre venda): a sequência de entradas pode diferir um
  pouco quando uma venda estaria aberta.
- Ativos: as 39 ações que passam na regra de liquidez do plano (volume >= US$ 2 bi/dia e spread <= 3 bps na demo),
  menos as 8 sem histórico na Dukascopy, e menos as que a regra de dados do `trend_acoes` já exclui (menos de 3 anos ou
  buraco de dados > 20 dias). Previsto: 31 ou menos.
- Custo por trade: 2 x 12 bps + o spread mediano de cada ação na demo (mediana das outras quando não há), vezes o peso.
- Cesta de comparação: as mesmas ações, compradas e mantidas, igual peso.

## Critérios (todos precisam passar; os mesmos do estudo C)

1. Retorno líquido > 0.
2. Sharpe diário >= 0,5.
3. Maioria dos anos positiva.
4. Positivo sem os 5 melhores trades.
5. Positivo com o custo dobrado.
6. Alfa contra a cesta > 0 com t > 2 (Newey-West, 10 defasagens).

**Expectativa registrada antes:** baixa. No teste das 81 ações o lado comprado rendeu +29,6% contra +172,7% da cesta.
O critério 6 deve falhar. Se falhar, o robô não opera ações nem na demo.

## Tentativas

66ª tentativa para o DSR (64 anteriores, mais o estudo C, mais este).

---

## Resultado (18/12/2026; saída completa em [`reports/saida.txt`](reports/saida.txt))

**NÃO PASSA: 5 de 6 critérios (falha o 6, o alfa). Nenhuma ação entra no robô por este estudo.**

31 ações, 1.759 trades de compra, 2018-01 a 2026-10.

| Critério | Resultado | |
|---|---|---|
| 1. Líquido > 0 | +91% | passa |
| 2. Sharpe diário >= 0,5 | 0,91 | passa |
| 3. Maioria dos anos positiva | 7 de 9 | passa |
| 4. Positivo sem os 5 melhores trades | +56% | passa |
| 5. Positivo com custo dobrado | +76% (Sharpe 0,75) | passa |
| 6. Alfa > 0 com t > 2 | alfa +2,3% a.a., t 0,79, beta 0,27 | **falha** |

O que isso quer dizer:

- Foi o melhor resultado dos estudos de ação, e bem melhor que o do teste de 81 ações (-21%), mas **não bate comprar e
  manter**: a cesta das mesmas 31 deu +261% (Sharpe 1,21). A estratégia fica em média 27% exposta ao mercado (beta 0,27)
  e o alfa de +2,3% ao ano é indistinguível de zero (t 0,79).
- A vantagem real é o **risco menor**: maior queda de -16% contra -38% da cesta. Isso é dinheiro parado em caixa, não
  talento de escolha; não aparece como alfa.
- Acerta só 19% dos trades; o bruto médio (+183 bps por trade) é pago por poucos trades grandes. Sem os 16 melhores
  o resultado cai a +26%. 24 das 31 ações dão positivo sozinhas. 2022 (-15%) e 2018 (-1%) foram os anos ruins.
- DSR 0,63 com 66 tentativas: acima de um sorteio, mas longe de confiável (referência de aprovação: 0,95).
- **Viés da escolha (limite sério):** a lista de 31 foi definida por volume de **2026**. NVDA, MU, AMD, PLTR e outras
  que ficaram líquidas e enormes são, em boa parte, vencedoras conhecidas depois do fato. O teste de 81 ações, sem esse
  filtro, deu negativo. Por isso este +91% provavelmente está inflado, e a leitura mais honesta é que **a diferença
  entre os dois estudos é em boa parte a escolha dos ativos**, não a regra.
- Limite: o "só comprado" é a aproximação descrita no desenho (trades de compra da simulação comprado-e-vendido).

Decisão: a regra do plano vale (todos os critérios): **não passa**, as ações não entram no robô. Ficam registradas como
a única linha com sinal parcial, para reavaliar só com dado novo (por exemplo, os trades da demo) ou com uma lista de
ativos escolhida por uma regra que não olhe o futuro (liquidez medida ano a ano), o que seria uma hipótese nova.
