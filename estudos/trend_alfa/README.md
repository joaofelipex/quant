# trend_alfa: o trend_19cripto é alfa ou só beta?

**Desenho pré-registrado em 07/12/2026, antes de baixar os dados e de calcular qualquer número deste estudo.**

## Configuração congelada

A mesma que roda na demo (`trend_19cripto`): 1 h, canal 55, ER >= 0,5, stop 2 ATR, sem trailing, tamanho por
volatilidade, comprado e vendido; custo de 35 bps ida e volta e funding da Binance. Nenhum parâmetro é ajustado.

## Teste A: alfa contra a cesta (2020-01 a 2026-10)

- Retorno **diário marcado a mercado** da estratégia (não o PnL lançado no dia da saída, que esconde o beta).
- Referência: cesta igual-peso das moedas vivas em cada dia, comprada e mantida.
- Regressão `estratégia = alfa + beta x cesta`, erro-padrão Newey-West (10 defasagens).
- **Passa se** alfa > 0 e t > 2. Informar também 2020–2024 e 2024-11 em diante, separados, e a versão mensal.

## Teste B: período nunca visto (2017-08 a 2019-12)

- Moedas das 19 com histórico spot na Binance antes de 2020 (as que tiverem menos de 60 dias ficam fora).
- Não há funding antes de set/2019: conta principal sem funding; estresse de 10% ao ano sobre o tempo em posição.
- **Passa se** (1) líquido positivo; (2) Sharpe diário >= 0,5; (3) maioria dos anos positiva; (4) positivo sem os 5
  melhores trades. São os mesmos critérios do `historico.py`.
- Limite conhecido: vender a descoberto essas moedas era difícil ou impossível na época.

## Checagem de uso de informação futura

O tamanho por volatilidade usa a mediana do ATR% de **toda a amostra** como referência (`sim.py`). Os dois testes são
repetidos com a mediana calculada só com o passado. É checagem, não escolha de variante.

## Tentativas

Nenhuma variante nova. O DSR continua sendo informado com 64 tentativas.

---

## Resultado (07/12/2026; saída completa em [`reports/saida.txt`](reports/saida.txt))

**Com o peso do `sim.py` os dois testes passam, o A por margem mínima; com o peso que o robô usa, o A reprova (ver
abaixo). A estratégia não está aprovada.**

### A. Alfa contra a cesta (2020-01 a 2026-10)

| | Alfa a.a. | t | Beta |
|---|---|---|---|
| Diário | +38,5% | 2,03 | 0,12 |
| Diário, peso causal | +41,1% | 2,00 | 0,13 |
| Mensal | +27,3% | 1,57 | 0,25 |
| Diário, só 2020-01 a 2024-11 | +28,8% | 1,42 | 0,10 |
| Diário, só 2024-11 a 2026-10 | +68,0% | 1,54 | 0,19 |

Correlação com a cesta de 0,20: não é só beta. Mas o t fica no limite, não passa na versão mensal nem em cada
subperíodo. Sharpe 1,00 contra 1,06 da cesta, com queda máxima muito menor (-51% contra -128%, somas simples).
DSR com 64 tentativas: 0,60.

### B. 2017-08 a 2019-12 (nunca usado)

| | Sem funding | Estresse 10% a.a. |
|---|---|---|
| Retorno / Sharpe | +228% / 1,42 | +217% / 1,35 |
| Cesta | +120% / 0,56 | |
| 2017 / 2018 / 2019 | +98% / +74% / +56% | +96% / +70% / +51% |
| Soma por trade, total e sem os 5 melhores | +202% / +44% | +191% / +34% |
| Alfa a.a. (t) | +87% (2,24) | +82% (2,12) |

Passa nos quatro critérios. 2018 foi positivo com a cesta em -68%.

### Com o peso que o robô usa (08/12/2026): este é o resultado que vale para a operação

O `runner._weight` usa a mediana do ATR% das **últimas 300 barras**, não a da amostra inteira nem a de todo o passado.
Checagem feita depois do resultado acima ([`peso_robo.py`](peso_robo.py), saída em
[`reports/saida_peso_robo.txt`](reports/saida_peso_robo.txt)).

| | Como no `sim.py` | Peso do robô |
|---|---|---|
| A: Sharpe / queda máxima | 1,00 / -51% | 0,76 / -66% |
| A: alfa diário (t) | +38,5% (2,03) | +26,5% (**1,41**) |
| A: alfa mensal (t) | +27,3% (1,57) | +14,6% (0,95) |
| A: DSR com 64 tentativas | 0,60 | 0,35 |
| B: Sharpe / queda máxima | 1,42 / -45% | 1,18 / -67% |
| B: sem os 5 melhores, sem funding / estresse 10% | +44% / +34% | +0,6% / **-9%** |

**Com a regra do robô, o teste A reprova.** O B passa na conta principal, o critério 4 por quase nada, e falha nele
com o estresse de funding.

### Ressalvas

- Moedas escolhidas entre as que sobreviveram até hoje; o viés é mais forte em 2017-2019.
- Em 2017 havia poucas moedas (a partir de 2), e vender a descoberto era difícil. Custo de 35 bps pode ser otimista.
- Resultado concentrado em poucos trades.
- Peso causal em 2017: queda máxima de -76% em vez de -45%.

### Achados sobre o código

- `sim.py` usa a mediana do ATR% da amostra inteira para o tamanho (informação futura). Muda pouco o Sharpe e o alfa,
  mas muda a queda máxima.
- `historico.py` descarta os trades ainda abertos no corte (24/11/2024). Marcados a mercado, 2020 a 11/2024 vai de
  cerca de +140% para +198% (peso causal: +155% para +225%).
