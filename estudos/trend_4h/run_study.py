"""trend_4h: regra de tendencia em barras de 4 h nas 5 criptos liquidas. Desenho e criterios no README, ao lado.

Uso:  python run_study.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent / "trend_alfa")]
ARGS, sys.argv = sys.argv[1:], sys.argv[:1]  # os modulos importados leem sys.argv

import run_study as ra  # noqa: E402  (trend_alfa: marcar, alfa, ler, peso_causal; ja poe src e trend_19cripto no path)

from quant.validation import deflated_sharpe_ratio, probabilistic_sharpe_ratio  # noqa: E402

COINS = ("BTC", "ETH", "SOL", "XRP", "BNB")
SPREAD_BPS = {"BTC": 15, "ETH": 27, "SOL": 29, "XRP": 50, "BNB": 14}  # mediana na demo da Kalshi, 18/12/2026
TAXA = 0.0024  # 2 x 12 bps
INI, FIM = "2020-09-01", ra.FIM
TENTATIVAS = 65


def barras_4h(d):
    g = d.set_index("datetime").resample("4h", label="left", closed="left")
    out = g.agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    out["n"] = g.close.count()
    return out[out.n == 4].drop(columns="n").reset_index()


def custo(c, mult):
    return mult * (TAXA + SPREAD_BPS[c] / 1e4)


def rodar(mult=1.0):
    dias = pd.date_range(INI, FIM)
    ret, bh, vivos, trades = {}, {}, {}, []
    for c in COINS:
        d = barras_4h(ra.ler(ra.DADOS / f"{c}USDT_1h.csv", INI, FIM))
        tr = ra.peso_causal(d, ra.sim.simulate(d, ra.CFG))
        f = ra.ler(ra.DADOS / f"{c}USDT_funding.csv", INI, FIM)
        fund = ra.sim.funding_of(tr, f)
        ra.COST = custo(c, mult)  # marcar() le o custo desta global
        ret[c] = ra.marcar(d, tr, fund, dias)
        vivos[c] = (dias >= d.datetime.min().floor("D")) & (dias <= d.datetime.max())
        bh[c] = d.set_index("datetime").close.resample("1D").last().reindex(dias).pct_change(fill_method=None)
        trades.append(tr.assign(fund=fund, c=c, custo=custo(c, mult)))
    vivos = pd.DataFrame(vivos, index=dias)
    n = vivos.sum(axis=1)
    estr = pd.DataFrame(ret, index=dias).where(vivos, 0.0).sum(axis=1) / n.where(n > 0, 1)
    cesta = pd.DataFrame(bh, index=dias).mean(axis=1).fillna(0.0)
    tr = pd.concat(trades, ignore_index=True)
    tr["ret"] = (tr.bruto - tr.custo * tr.w + tr.fund) / n.reindex(tr.t1.dt.floor("D")).to_numpy()
    return estr, cesta, tr, n


def main():
    estr, cesta, tr, n = rodar()
    estr2, _, _, _ = rodar(2.0)
    print(f"{len(tr)} trades em {tr.c.nunique()} moedas ({n.min()} a {n.max()} ao mesmo tempo), {INI} a {FIM}")
    print(f"estrategia {ra.resumo(estr)}\ncesta      {ra.resumo(cesta)}")
    print("por moeda (soma dos retornos por trade, ja com custo e funding):")
    for c, g in tr.groupby("c"):
        print(f"  {c}: {len(g)} trades, {g.ret.sum() * 100:+.1f}%, bruto medio {g.bruto.mean() * 1e4:+.1f} bps "
              f"x peso, custo {g.custo.iloc[0] * 1e4:.0f} bps")
    anos = {a: x.sum() for a, x in estr.groupby(estr.index.year)}
    for a, x in estr.groupby(estr.index.year):
        print(f"  {a} {ra.resumo(x)} | cesta {cesta[cesta.index.year == a].sum() * 100:+.0f}%")
    for lado, nome in ((1, "so comprado"), (-1, "so vendido")):
        print(f"  {nome}: {tr[tr.s == lado].ret.sum() * 100:+.1f}% (soma por trade)")
    ordem = tr.ret.sort_values(ascending=False)
    sem5 = ordem.iloc[5:].sum()
    a, t, b = ra.alfa(estr, cesta, 10, 365)
    sharpe = estr.mean() / estr.std() * np.sqrt(365)
    print(f"total por trade {ordem.sum() * 100:+.1f}%; sem os 5 melhores {sem5 * 100:+.1f}%")
    print(f"custo dobrado: {ra.resumo(estr2)}")
    print(f"alfa {a * 100:+.1f}% a.a. (t {t:+.2f}), beta {b:+.2f}")
    print(f"PSR {probabilistic_sharpe_ratio(estr):.3f} | DSR com {TENTATIVAS} tentativas "
          f"{deflated_sharpe_ratio(estr, TENTATIVAS):.3f}")
    crit = [("1 liquido > 0", estr.sum() > 0), ("2 Sharpe >= 0,5", sharpe >= 0.5),
            ("3 maioria dos anos positiva", sum(v > 0 for v in anos.values()) > len(anos) / 2),
            ("4 positivo sem os 5 melhores", sem5 > 0), ("5 positivo com custo dobrado", estr2.sum() > 0),
            ("6 alfa > 0 com t > 2", a > 0 and t > 2)]
    print("\nCRITERIOS")
    for nome, ok in crit:
        print(f"  {'PASSA ' if ok else 'FALHA '} {nome}")
    print(f"=> {sum(ok for _, ok in crit)} de 6")


if __name__ == "__main__":
    main()
