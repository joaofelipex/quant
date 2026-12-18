# Modo real: travões e o que fica com você

**Escrito em 18/12/2026.** Este arquivo descreve as proteções do código. Ele não aprova nenhuma estratégia: nenhuma
passou nos critérios (ver `PLANO.md`), e passar na demo não aprova dinheiro real.

## O que o código trava (todos têm teste)

| Travão | Onde | Efeito |
|---|---|---|
| Limites sem valor padrão | `config.live_limits` | Em `QUANT_MODE=live` o robô não sobe sem `QUANT_NOTIONAL` (USD por entrada), `QUANT_MAX_DAILY_LOSS` e `QUANT_MAX_CUM_LOSS` |
| Confirmação amarrada aos números | `QUANT_LIVE_CONFIRM` | Tem de repetir os três limites (`kalshi:20:5:50` = US$ 20 por entrada, perda diária 5, acumulada 50). Mudou um número, tem de reconfirmar |
| Trava de mainnet | `QUANT_ALLOW_MAINNET=yes-i-know` | Já existia; continua exigida |
| Perda acumulada | `RiskLimits.max_cum_loss` | Trava as entradas de vez ao somar a perda limite. **Não some na virada do dia** e sobrevive a reinício; só uma pessoa destrava |
| Teto por ordem | `RiskLimits.max_order_usd` | Recusa entrada acima de 2x o valor por entrada (o tamanho por volatilidade chega a 2x) |
| Preço fora do candle | `KalshiPriceOffFeed` | Em produção, recusa a entrada se o preço do mercado estiver a mais de 3% do candle. Só entrada; saída nunca é bloqueada |
| Já existiam | `risk.py`, `kalshi.py`, `runner.py` | Perda diária, trades por dia, dado atrasado, spread > 1%, livro longe do preço justo, stop obrigatório na corretora (sem stop, fecha e trava), perda anormal trava tudo (`ANOMALIA`), `KILL` fecha tudo |

Não liguei o modo real para vários ativos: `build_multi` continua só para a demo (`testnet`). O modo real roda um ativo
por processo.

## O que só você faz

1. Criar e guardar as chaves da conta real (nunca no chat, nunca no repositório).
2. Definir os três limites e a frase de confirmação com valores que você aceite perder por inteiro.
3. Ligar `QUANT_MODE=live` e `QUANT_ALLOW_MAINNET=yes-i-know` na VM.
4. Testar o `KILL` com posição aberta de valor mínimo antes de confiar nele.

## Antes de ligar

- Medir o custo real com `python -m quant.custo` (precisa de trades gravados com a versão nova do robô).
- Escolher o ativo líquido de menor spread medido; na demo BTC e BNB têm os menores (15 e 14 bps).
- Começar com o menor contrato possível. Um erro de configuração custa o valor por entrada, não a conta inteira.
