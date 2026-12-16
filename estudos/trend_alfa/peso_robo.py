"""Testes A e B com o peso por volatilidade que o robo usa (runner._weight): mediana do ATR% das ultimas 300 barras.

Checagem feita depois do resultado principal; nao e variante nova, e a regra que esta em operacao.
Uso:  python peso_robo.py   (depois de ``run_study.py baixar``)
"""
import numpy as np
import run_study as r

JANELA = 300  # warmup do Runner


def peso_robo(d, tr):
    ind = r.sim.tf.add_indicators(d, donchian_period=r.CFG["dc"])
    apct = ind.atr / ind.close
    ref = apct.rolling(JANELA, min_periods=1).median()
    razao = (ref / apct).clip(0.5, 2.0).fillna(1.0).to_numpy()
    i = np.searchsorted(ind.datetime.to_numpy(), tr.t0.to_numpy()) - 1  # barra do sinal = anterior a entrada
    w = razao[np.clip(i, 0, None)]
    return tr.assign(bruto=tr.bruto / tr.w * w, w=w)


r.peso_causal = peso_robo  # rodar(..., causal=True) passa a usar o peso do robo

if __name__ == "__main__":
    print("PESO DO ROBO (mediana de 300 barras): onde se le 'peso causal', e este peso")
    r.teste_a(True)
    for estresse in (0.0, 0.10):
        r.teste_b(True, estresse)
