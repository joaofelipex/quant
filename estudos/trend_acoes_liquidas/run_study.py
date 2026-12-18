"""Tendencia so comprada nas acoes liquidas. Desenho e criterios no README, ao lado.

Uso:  python run_study.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent / "trend_acoes")]
ARGS, sys.argv = sys.argv[1:], sys.argv[:1]  # o tune le sys.argv ao ser importado

import acoes  # noqa: E402  (carregar, universo, spread, nw, resumo; ja poe src e trend_19cripto no path)
import sim  # noqa: E402

from quant.validation import deflated_sharpe_ratio, probabilistic_sharpe_ratio  # noqa: E402

LIQUIDAS = ("NVDA MU ANT AAPL SPCX AMD TSLA MSFT META SNDK AMZN GOOGL AVGO INTC TSM MRVL LLY ORCL PLTR DELL STX AMAT "
            "GEV WDC SKHY LRCX V WMT BRKB ASML NFLX COST JPM PANW CRWD UNH CSCO JNJ XOM").split()
SEM_HISTORICO = "ANT SPCX SNDK SKHY GEV STX ASML CRWD".split()
TENTATIVAS = 66


def simular_comprado(d):
    """Como ``acoes.simular``, mas so com os trades de compra."""
    tr = sim.simulate(d, acoes.ATUAL)
    tr = tr[tr.s == 1].reset_index(drop=True)
    ind = sim.tf.add_indicators(d, donchian_period=acoes.ATUAL["dc"])
    apct = ind.atr / ind.close
    razao = (apct.rolling(300, min_periods=1).median() / apct).clip(0.5, 2.0).fillna(1.0).to_numpy()
    t, o, c = d.datetime.to_numpy(), d.open.to_numpy(), d.close.to_numpy()
    i0 = np.searchsorted(t, tr.t0.to_numpy())
    i1 = np.searchsorted(t, tr.t1.to_numpy())
    w = razao[np.clip(i0 - 1, 0, None)]
    unit = tr.bruto.to_numpy() / tr.w.to_numpy()
    barra = np.zeros(len(d))
    for k in range(len(tr)):
        e = o[i0[k]]
        caminho = np.concatenate([[e], c[i0[k]:i1[k]], [e * (1 + unit[k])]])
        barra[i0[k]:i1[k] + 1] += w[k] * np.diff(caminho) / e
    return tr.assign(w=w, bruto=unit * w, i1=i1), barra


def main():
    dados, fora = acoes.universo()
    dados = {a: d for a, d in dados.items() if a in LIQUIDAS and a not in SEM_HISTORICO}
    sp = {a: acoes.spread(d.attrs["velas_kalshi"]) for a, d in dados.items()}
    mediana = float(np.median([v for v in sp.values() if v is not None]))
    sp = {a: mediana if v is None else v for a, v in sp.items()}

    trades, series, cesta = [], {}, {}
    for a, d in dados.items():
        tr, barra = simular_comprado(d)
        custo = (2 * acoes.TAXA + sp[a]) * tr.w.to_numpy()
        dia = d.datetime.dt.floor("D")
        cols = {"sem": barra.copy()}
        for nome, mult in (("liq", 1), ("dobro", 2)):
            x = barra.copy()
            np.add.at(x, tr.i1.to_numpy(), -mult * custo)
            cols[nome] = x
        series[a] = pd.DataFrame(cols, index=dia).groupby(level=0).sum()
        cesta[a] = d.groupby(dia).close.last().pct_change()
        trades.append(tr.assign(ativo=a, liq=tr.bruto - custo, custo=custo, dia=pd.to_datetime(tr.t1).dt.floor("D")))

    tr = pd.concat(trades, ignore_index=True)
    dias = pd.DatetimeIndex(sorted(set().union(*[s.index for s in series.values()])))
    vivos = pd.DataFrame({a: pd.Series(True, s.index).reindex(dias[(dias >= s.index[0]) & (dias <= s.index[-1])],
                                                              fill_value=True) for a, s in series.items()}).reindex(dias)
    n = vivos.notna().sum(axis=1)
    port = {c: sum(s[c].reindex(dias, fill_value=0.0) for s in series.values()) / n for c in ("sem", "liq", "dobro")}
    bh = pd.DataFrame(cesta).reindex(dias).mean(axis=1).fillna(0.0)
    y = port["liq"]

    print(f"{len(dados)} acoes ({' '.join(dados)}), {len(tr)} trades de compra, {dias[0].date()} a {dias[-1].date()}")
    print(f"fora pela regra de dados: { {a: v for a, v in fora.items() if a in LIQUIDAS} }")
    print(f"por trade (bps): bruto {tr.bruto.mean() * 1e4:+.1f}, custo {tr.custo.mean() * 1e4:.1f}, acerto "
          f"{(tr.liq > 0).mean():.0%}; spread mediano {mediana * 1e4:.1f} bps")
    for rot, c in (("liquido", "liq"), ("sem custo", "sem"), ("custo dobrado", "dobro")):
        print(f"{rot:<15} {acoes.resumo(port[c])}")
    print(f"{'cesta mantida':<15} {acoes.resumo(bh)}")
    anos = y.groupby(y.index.year).sum()
    for ano, x in y.groupby(y.index.year):
        print(f"{ano}            {acoes.resumo(x)} | cesta {bh[bh.index.year == ano].sum() * 100:+.0f}%")
    beta, t = acoes.nw(y.to_numpy(), bh.to_numpy())
    print(f"\nalfa contra a cesta {beta[0] * 252 * 100:+.1f}% a.a. (t = {t[0]:.2f}), beta {beta[1]:+.2f}")
    ordem = (tr.liq / n.reindex(tr.dia).to_numpy()).sort_values(ascending=False)
    print("sem os melhores trades: " + ", ".join(f"{k}: {ordem.iloc[k:].sum() * 100:+.1f}%" for k in (5, 16)))
    g = tr.groupby("ativo").liq.sum()
    print(f"acoes positivas sozinhas: {(g > 0).sum()} de {len(g)}")
    print(f"PSR {probabilistic_sharpe_ratio(y):.3f} | DSR com {TENTATIVAS} tentativas "
          f"{deflated_sharpe_ratio(y, TENTATIVAS):.3f}")
    sharpe = y.mean() / y.std() * np.sqrt(252)
    crit = [("1 liquido > 0", y.sum() > 0), ("2 Sharpe >= 0,5", sharpe >= 0.5),
            ("3 maioria dos anos positiva", (anos > 0).sum() > len(anos) / 2),
            ("4 positivo sem os 5 melhores", ordem.iloc[5:].sum() > 0),
            ("5 positivo com custo dobrado", port["dobro"].sum() > 0), ("6 alfa > 0 com t > 2", beta[0] > 0 and t[0] > 2)]
    print("\nCRITERIOS")
    for nome, ok in crit:
        print(f"  {'PASSA ' if ok else 'FALHA '} {nome}")
    print(f"=> {sum(ok for _, ok in crit)} de 6")


if __name__ == "__main__":
    main()
