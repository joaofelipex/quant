"""trend_alfa: alfa do trend_19cripto contra a cesta e teste em 2017-2019. Desenho no README, ao lado.

Uso:  python run_study.py baixar    # data.binance.vision -> dados/raw/binance/alfa/
      python run_study.py
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(AQUI.parent / "trend_19cripto")]
ARGS, sys.argv = sys.argv[1:], sys.argv[:1]  # o tune le sys.argv ao ser importado

import sim  # noqa: E402
from tune import COINS  # noqa: E402

from quant.data import fetch_binance, fetch_funding  # noqa: E402
from quant.validation import deflated_sharpe_ratio, probabilistic_sharpe_ratio  # noqa: E402

DADOS = RAIZ / "dados" / "raw" / "binance" / "alfa"
CFG = dict(dc=55, er=0.5, stop=2.0, trail=0, vol=True)
COST = 0.0035
FIM = "2026-10-31"


def baixar():
    DADOS.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        for c in COINS:
            s = f"{c}USDT"
            for nome, ini, fn in (("1h", "2017-08", lambda m, s=s: fetch_binance.fetch_month(s, "1h", m)),
                                  ("funding", "2019-09", lambda m, s=s: fetch_funding.fetch_month(s, m))):
                destino = DADOS / f"{s}_{nome}.csv"
                if destino.exists():
                    continue
                partes = [d for d in pool.map(fn, fetch_binance.month_range(ini, FIM[:7])) if d is not None]
                if not partes:
                    print(s, nome, "nada disponivel")
                    continue
                d = pd.concat(partes).drop_duplicates("datetime").sort_values("datetime")
                d.to_csv(destino, index=False)
                print(f"{s} {nome}: {len(d)} linhas desde {d.datetime.min().date()} ({len(partes)} meses)", flush=True)


def ler(path, ini, fim):
    d = pd.read_csv(path)
    d["datetime"] = pd.to_datetime(d.datetime, utc=True, format="ISO8601").dt.tz_localize(None)
    d = d[(d.datetime >= ini) & (d.datetime < pd.Timestamp(fim) + pd.Timedelta(1, "D"))]
    return d.sort_values("datetime").reset_index(drop=True)


def peso_causal(d, tr):
    """Refaz o peso por volatilidade com a mediana do ATR% conhecida ate a barra do sinal (sem olhar o futuro)."""
    ind = sim.tf.add_indicators(d, donchian_period=CFG["dc"])
    apct = ind.atr / ind.close
    ref = apct.expanding(min_periods=1).median()
    razao = (ref / apct).clip(0.5, 2.0).fillna(1.0).to_numpy()
    i = np.searchsorted(ind.datetime.to_numpy(), tr.t0.to_numpy()) - 1  # barra do sinal = anterior a entrada
    w = razao[np.clip(i, 0, None)]
    return tr.assign(bruto=tr.bruto / tr.w * w, w=w)


def marcar(d, tr, fund, dias):
    """Retorno diario marcado a mercado de uma moeda (fracao do capital da moeda)."""
    fech = d.set_index("datetime").close.resample("1D").last().ffill().reindex(dias).to_numpy()
    abre = d.set_index("datetime").open
    out = np.zeros(len(dias))
    ent = dias.get_indexer(tr.t0.dt.floor("D"))
    sai = dias.get_indexer(tr.t1.dt.floor("D"))
    for k, t in enumerate(tr.itertuples()):
        a, b = ent[k], sai[k]
        e = abre.loc[t.t0]
        saida = e * (1 + t.bruto / (t.w * t.s))
        marcas = np.concatenate([[e], fech[a:b], [saida]])
        out[a:b + 1] += np.diff(marcas) / e * t.s * t.w
        out[b] -= COST * t.w
        out[a:b + 1] += fund[k] / (b - a + 1)
    return out


def rodar(ini, fim, causal=False, estresse=0.0):
    dias = pd.date_range(ini, fim)
    ret, bh, vivos, trades = {}, {}, {}, []
    for c in COINS:
        path = DADOS / f"{c}USDT_1h.csv"
        if not path.exists():
            continue
        d = ler(path, ini, fim)
        if len(d) < 24 * 60:
            continue
        tr = sim.simulate(d, CFG)
        if causal:
            tr = peso_causal(d, tr)
        fpath = DADOS / f"{c}USDT_funding.csv"
        f = ler(fpath, ini, fim) if fpath.exists() else None
        fund = sim.funding_of(tr, f) if f is not None and len(f) else np.zeros(len(tr))
        horas = (tr.t1 - tr.t0).dt.total_seconds().to_numpy() / 3600
        fund = fund - estresse * tr.w.to_numpy() * horas / 8760
        ret[c] = marcar(d, tr, fund, dias)
        vivos[c] = (dias >= d.datetime.min().floor("D")) & (dias <= d.datetime.max())
        bh[c] = d.set_index("datetime").close.resample("1D").last().reindex(dias).pct_change(fill_method=None)
        trades.append(tr.assign(fund=fund, c=c))
    vivos = pd.DataFrame(vivos, index=dias)
    n = vivos.sum(axis=1)
    estr = pd.DataFrame(ret, index=dias).where(vivos, 0.0).sum(axis=1) / n.where(n > 0, 1)
    cesta = pd.DataFrame(bh, index=dias).mean(axis=1).fillna(0.0)
    tr = pd.concat(trades, ignore_index=True)
    tr["ret"] = (tr.bruto - COST * tr.w + tr.fund) / n.reindex(tr.t1.dt.floor("D")).to_numpy()
    return estr, cesta, tr, n


def alfa(y, x, lags, por_ano):
    """OLS com erro-padrao Newey-West; devolve (alfa anualizado, t do alfa, beta)."""
    X = np.column_stack([np.ones(len(x)), x.to_numpy()])
    inv = np.linalg.inv(X.T @ X)
    b = inv @ X.T @ y.to_numpy()
    u = X * (y.to_numpy() - X @ b)[:, None]
    s = u.T @ u
    for k in range(1, lags + 1):
        g = u[k:].T @ u[:-k]
        s += (1 - k / (lags + 1)) * (g + g.T)
    cov = inv @ s @ inv
    return b[0] * por_ano, b[0] / np.sqrt(cov[0, 0]), b[1]


def resumo(x):
    q = x.cumsum()
    return (f"retorno {q.iloc[-1] * 100:+7.1f}% | Sharpe {x.mean() / x.std() * np.sqrt(365):5.2f} | "
            f"maior queda {(q - q.cummax().clip(lower=0)).min() * 100:6.1f}%")


def teste_a(causal):
    estr, cesta, _, _ = rodar("2020-01-01", FIM, causal)
    print(f"\n### Teste A ({'peso causal' if causal else 'como no sim.py'})")
    for nome, ini, fim in (("2020-01 a 2026-10", "2020-01-01", FIM), ("2020-01 a 2024-11", "2020-01-01", "2024-11-24"),
                           ("2024-11 a 2026-10", "2024-11-25", FIM)):
        y, x = estr[ini:fim], cesta[ini:fim]
        a, t, b = alfa(y, x, 10, 365)
        my, mx = y.resample("MS").sum(), x.resample("MS").sum()
        am, tm, bm = alfa(my, mx, 3, 12)
        print(f"{nome}\n  estrategia {resumo(y)}\n  cesta      {resumo(x)}")
        print(f"  diario: alfa {a * 100:+.1f}% a.a. (t {t:+.2f}), beta {b:+.2f}, correlacao {y.corr(x):+.2f}")
        print(f"  mensal: alfa {am * 100:+.1f}% a.a. (t {tm:+.2f}), beta {bm:+.2f}")
    print(f"PSR {probabilistic_sharpe_ratio(estr):.3f} | DSR com 64 tentativas {deflated_sharpe_ratio(estr, 64):.3f}")


def teste_b(causal, estresse):
    estr, cesta, tr, n = rodar("2017-08-17", "2019-12-31", causal, estresse)
    rot = f"{'peso causal' if causal else 'como no sim.py'}, estresse de funding {estresse:.0%} a.a."
    print(f"\n### Teste B ({rot}): {len(tr)} trades, {tr.c.nunique()} moedas ({n.min()} a {n.max()} ao mesmo tempo)")
    print(f"estrategia {resumo(estr)}\ncesta      {resumo(cesta)}")
    for ano, x in estr.groupby(estr.index.year):
        print(f"  {ano} {resumo(x)} | cesta {cesta[cesta.index.year == ano].sum() * 100:+.0f}%")
    for lado, nome in ((1, "so comprado"), (-1, "so vendido")):
        print(f"  {nome}: {tr[tr.s == lado].ret.sum() * 100:+.1f}% (soma por trade)")
    ordem = tr.ret.sort_values(ascending=False)
    print(f"  total por trade {ordem.sum() * 100:+.1f}%; sem os 5 melhores {ordem.iloc[5:].sum() * 100:+.1f}%")
    a, t, b = alfa(estr, cesta, 10, 365)
    print(f"  alfa {a * 100:+.1f}% a.a. (t {t:+.2f}), beta {b:+.2f}")


def main():
    if ARGS == ["baixar"]:
        return baixar()
    for causal in (False, True):
        teste_a(causal)
    for causal in (False, True):
        for estresse in (0.0, 0.10):
            teste_b(causal, estresse)


if __name__ == "__main__":
    main()
