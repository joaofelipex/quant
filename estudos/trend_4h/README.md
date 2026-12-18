# trend_4h: a regra de tendência em barras de 4 h, nas 5 criptos líquidas

**Desenho pré-registrado em 18/12/2026, antes de calcular qualquer número deste estudo.** Vem do item C de
[`plano_estrategias/PLANO.md`](../plano_estrategias/PLANO.md). Só estudo offline: nada vai para o robô nem para a VM.

## Configuração congelada (uma variante, nenhum ajuste)

- Ativos: BTC, ETH, SOL, XRP, BNB (os que passam na regra de liquidez do plano).
- Barras de 4 h (UTC), montadas a partir das barras de 1 h da Binance já baixadas em `dados/raw/binance/alfa/`.
  Barra com menos de 4 horas de dados fica fora.
- Regra do robô: canal Donchian 55 (em barras de 4 h), ER >= 0,5, stop 2 ATR, sem trailing, comprado e vendido.
- Tamanho por volatilidade com mediana do ATR% **só do passado** (a mesma versão causal do robô).
- Período: 2020-09-01 a 2026-10-31 (SOL só tem dados a partir de meados de 2020).
- Custo por trade (ida e volta): 2 x 12 bps de taxa da Kalshi + o spread mediano da demo de cada ativo, medido em
  18/12 (BTC 15, ETH 27, SOL 29, XRP 50, BNB 14 bps), mais o funding real da Binance. O spread da demo é maior que o
  do mercado real nas criptos: o custo é conservador.

## Critérios (todos precisam passar)

1. Retorno líquido > 0.
2. Sharpe diário >= 0,5.
3. Maioria dos anos (calendário, incluindo os parciais) positiva.
4. Positivo sem os 5 melhores trades.
5. Positivo com o custo (taxa + spread) dobrado.
6. Alfa contra a cesta das 5 (comprada e mantida) > 0 com t > 2, Newey-West com 10 defasagens, retorno diário
   marcado a mercado.

Se falhar em qualquer um, a 4 h **não** vai para a demo e fica registrado aqui. Se passar, o código de 4 h no robô
é um pedido separado, e passar aqui não aprova dinheiro real.

## Tentativas

Conta como a 65ª tentativa para o DSR (as 64 anteriores mais esta).

---

## Resultado (18/12/2026; saída completa em [`reports/saida.txt`](reports/saida.txt))

**NÃO PASSA: 4 de 6 critérios. A 4 h não vai para a demo.**

| Critério | Resultado | |
|---|---|---|
| 1. Líquido > 0 | +260% (soma dos retornos diários) | passa |
| 2. Sharpe diário >= 0,5 | 0,43 | **falha** |
| 3. Maioria dos anos positiva | 6 de 7 | passa |
| 4. Positivo sem os 5 melhores trades | +67% | passa |
| 5. Positivo com custo dobrado | +220% | passa |
| 6. Alfa > 0 com t > 2 | alfa -6,6% a.a., t -0,15, beta 0,65 | **falha** |

O que isso quer dizer:

- A estratégia ganhou dinheiro, mas **menos que simplesmente comprar e manter as 5 moedas** (+462%, Sharpe 1,06). O
  retorno vem do beta (0,65) e não de alfa: contra a cesta, o alfa é negativo e indistinguível de zero.
- O lado **comprado** deu +299% e o **vendido** -39%. Isso é o mercado de alta das criptos, não habilidade de timing.
- Por moeda: BTC, SOL, BNB e ETH positivas; **XRP negativa** (-28%), com custo de 74 bps por trade na demo.
- 2025 foi ruim (-31% contra +14% da cesta).
- PSR 0,85 e DSR 0,11 com 65 tentativas: sem confiança estatística.
- A "maior queda" aparece como -234% porque o estudo soma retornos diários de cinco fatias com peso de até 2x, sem
  recompor o capital; use só para comparar com a cesta (-126% na mesma conta), não como perda real possível.
- Limite: a janela é uma alta forte das criptos (cesta +462%), e o spread de custo vem da demo, maior que o real.

Decisão: o código de barras de 4 h **não** será escrito. Só "sim" explícito do usuário com hipótese nova reabre isso.
