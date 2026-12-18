# Plano: várias estratégias, só em ativos líquidos

**Status:** proposta de 18/12/2026, escrita antes de rodar qualquer número novo. Nada foi mudado na VM.
Só demo (Kalshi testnet). Passar em um critério daqui **não aprova dinheiro real**.

## 1. Regra de liquidez (fixada hoje, por volume e não por desempenho)

| Classe | Regra | Ativos que passam |
|---|---|---|
| Cripto | volume real >= US$ 1 bi/dia (mediana de 60 dias, Yahoo) | BTC, ETH, SOL, XRP, BNB |
| Ações | volume real >= US$ 2 bi/dia **e** spread mediano na demo <= 3 bps | 39 (lista abaixo); 31 têm histórico para teste |

Ações que passam: NVDA MU ANT AAPL SPCX AMD TSLA MSFT META SNDK AMZN GOOGL AVGO INTC TSM MRVL LLY ORCL PLTR DELL STX AMAT
GEV WDC SKHY LRCX V WMT BRKB ASML NFLX COST JPM PANW CRWD UNH CSCO JNJ XOM. Sem histórico na Dukascopy (ficam só para a
demo): ANT, SPCX, SNDK, SKHY, GEV, STX, ASML, CRWD.

Limites conhecidos: o volume é uma foto de 2026 (ativo líquido hoje pode não ter sido em 2018); o spread da demo é
bem maior que o do mercado real nas criptos (XRP 50 bps na demo). Revisão da lista: só por esta regra, a cada 3 meses,
nunca por resultado.

## 2. O que já foi testado (não repetir)

| Estratégia | Resultado |
|---|---|
| trend 1h comprado e vendido, 19 criptos (a da demo) | inconclusivo; DSR não passa; roda na demo para juntar evidência |
| trend ETH em 15 min, 1 h, 4 h (`trend_eth_tf`) | reprovada |
| momentum diário (`tsmom_cripto`) | sem poder estatístico (alfa t = 0,75) |
| momentum entre ativos (`xsmom_cripto`) | reprovada (falha 3 dos 5 critérios) |
| carry de funding (`funding_carry`) | reprovada (risco de cauda) |
| trend em multimercado e com peso do robô | reprovadas |
| trend em 81 ações (`trend_acoes`, 17/12) | reprovada, 0 de 6 critérios |

## 3. Limites técnicos do robô (lidos no código em 18/12; atualizado no mesmo dia)

- ~~Um processo tem uma regra para todos os ativos.~~ Resolvido no código (ainda não na VM): `QUANT_STRATEGIES` cria
  estratégias com regra própria, como no exemplo abaixo.
- A Kalshi tem **uma posição líquida por mercado**: duas estratégias no mesmo ativo se anulariam. O robô **recusa
  subir** se um ativo estiver em duas estratégias.
- ~~O `trades.csv` não identifica a estratégia.~~ Resolvido no código: coluna `estrategia`, que conta o trade para quem
  abriu a posição, mesmo se o ativo mudar de estratégia com ela aberta.
- O feed da Kalshi só tem 1 min, 5 min, 15 min e 1 h. Operar 4 h exige reamostrar a partir de 1 h (código novo).

Exemplo de `runtime.env` com duas estratégias (só ilustração, **não aplicado**):

```
QUANT_ASSETS=BTC,ETH,SOL,XRP,BNB,NVDA,AAPL     # todos os ativos do robô (o painel lê daqui)
QUANT_STRATEGY=trend_1h                        # rótulo da regra global, que fica com o que sobrar
QUANT_STRATEGIES=acoes_long
QUANT_ACOES_LONG_ASSETS=NVDA,AAPL              # precisam estar também em QUANT_ASSETS
QUANT_ACOES_LONG_DIRECTION=long                # o que não for trocado vem da regra global
```

Cada estratégia pode trocar: `DIRECTION`, `TIMEFRAME`, `DONCHIAN`, `ER`, `STOP_ATR`, `TRAIL_ATR`, `VOL_SIZE`,
`NOTIONAL`, `MAX_DAILY_LOSS`, `FLOW_MIN`, com as mesmas faixas do painel. Valem para todas juntas: perda do dia somada
(`QUANT_MAX_TOTAL_LOSS`), perda acumulada, `ANOMALIA` e `KILL`. O painel ainda mostra só a regra global e não edita
estratégias (só pela VM). Ele também avalia "barra atrasada" pelo tempo gráfico global, então deixe a regra global
no maior tempo gráfico.

## 4. Estratégias do plano

**A. Trend 1 h, comprado e vendido (em curso).** Passa a operar só as 5 criptos líquidas. Critérios de
`trend_19cripto/criterios_demo.md`, com uma mudança que **proponho**: a janela só termina com >= 50 trades fechados
**nas 5 criptos** (hoje são 12 trades nas 19). Com 5 ativos o ritmo cai para uns 3 a 5 trades por semana, então a janela
de 18/01/2027 provavelmente será prorrogada. As 12 trades já feitas ficam no registro, fora da contagem.

**B. Trend 1 h só comprado.** Não precisa rodar à parte: é o lado comprado de A. Para não colidir com A, é lido
separando os trades de A por lado. Critério definido agora: o lado comprado só é considerado se, com >= 25 trades
comprados, o resultado líquido for > 0 **e** o lado vendido, lido igual, não for melhor que ele no mesmo período.

**C. Trend em 4 h, 5 criptos líquidas (estudo offline primeiro).** Uma variante só, sem ajuste: barras de 4 h, canal 55,
ER 0,5, stop 2 ATR, tamanho por volatilidade, comprado e vendido, 2020-09 a 2026-10, custo 2 x 12 bps + spread mediano da
demo de cada ativo + funding da Binance. Critérios (todos): (1) líquido > 0; (2) Sharpe diário >= 0,5; (3) maioria dos
anos positiva; (4) positivo sem os 5 melhores trades; (5) positivo com custo dobrado; (6) alfa sobre a cesta das 5 > 0
com t > 2 (Newey-West, 10 defasagens). Se falhar, fica registrado e a 4 h não vai para a demo. Se passar, o passo
seguinte (código de 4 h) é um pedido separado.

> **Resultado de C (18/12): reprovada, 4 de 6 critérios** (Sharpe 0,43; alfa -6,6% a.a., t -0,15). Ver
> [`trend_4h/README.md`](../trend_4h/README.md). O código de 4 h não será escrito.

**D. Estratégia de IA (`quant-agent`).** Não verifiquei se está ligada. Passo do plano: ler o estado dela na VM (só
leitura) e separar os trades dela pela origem. Não ligo nem mudo nada sem sim.

**E. Trend em ações líquidas, só comprado (estudo offline).** Dados já baixados, 31 ações. Mesma regra da demo, uma
variante, mesmos 6 critérios de C com a cesta das 31 como comparação. **Expectativa baixa:** no teste de 81 ações o lado
comprado rendeu +29,6% contra +172,7% da cesta mantida, então o critério (6) provavelmente falha. Entra no plano
por ser barato (minutos) e para fechar a pergunta com número.

> **Resultado de E (18/12): não passa, 5 de 6** (alfa +2,3% a.a., t 0,79; Sharpe 0,91, maior queda -16% contra -38% da
> cesta). Com viés de escolha: a lista nasceu do volume de 2026. Ver
> [`trend_acoes_liquidas/README.md`](../trend_acoes_liquidas/README.md). Ações não entram no robô.

**F. Carry de funding, momentum entre ativos, trend em ações comprado e vendido.** Já reprovados: não voltam sem dado
novo ou hipótese nova.

## 5. Controle de tentativas e de risco

- Cada estudo novo (C, E) conta como tentativa e entra no DSR, junto com as 64 já contadas.
- Cada estratégia é avaliada separada, com critério próprio e mínimo de 50 trades (ou o mínimo do estudo).
- Risco da demo inalterado: nocional 20, perda diária 3, perda total 100, trava de anomalia, KILL.
- Resultados negativos ficam escritos em `estudos/`.

## 6. Ordem e o que depende de um sim novo

1. Estudos C e E: local, sem VM, sem sim extra além deste plano.
2. Troca de `QUANT_ASSETS` para as 5 criptos na VM e reinício do robô: **precisa de sim próprio**.
3. Verificação da IA (D): leitura na VM, **precisa de sim próprio**.
4. Código de 4 h, se C passar: pedido separado.
5. Revisão geral: 18/01/2027 (ou quando A fechar a janela).
