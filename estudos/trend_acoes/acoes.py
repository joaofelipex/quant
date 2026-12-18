"""O trend_follow da demo (sem ajustes) nas acoes. Desenho e criterio no README, registrados antes.

Uso:  python acoes.py baixar     # Dukascopy (velas 1h), Yahoo (desdobramentos) e Kalshi demo (spread)
      python acoes.py checar     # saltos que sobraram depois da correcao; nao calcula resultado
      python acoes.py            # o teste
"""
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(AQUI.parent / "trend_19cripto"), str(AQUI.parent / "trend_multimercado")]
import multimercado as mm  # noqa: E402  (baixar_mes e ler)
from quant.live import assets  # noqa: E402
from quant.validation import deflated_sharpe_ratio, probabilistic_sharpe_ratio  # noqa: E402

ACOES = ("AAPL ABBV ABT ACN ADBE ADI ADP AMAT AMD AMGN AMZN ANET ANT APH APP ARM ASML AVGO AXP BA BABA BAC BKNG BLK BRKB C "
         "CAT COP COST CRM CRWD CSCO CVX DE DELL DHR DIS ETN GE GEV GILD GOOGL GS HD IBM INTC ISRG JNJ JPM KLAC KO LIN LLY "
         "LMT LRCX MA MAR MCD META MRK MRVL MS MSFT MU NEE NEM NFLX NOW NVDA ORCL PANW PEP PFE PG PLD PLTR PM QCOM RTX "
         "SBUX SCHW SHOP SKHY SNDK SPCX STX TJX TMO TMUS TSLA TSM TXN UBER UNH UNP V VZ WDC WELL WFC WMT XOM").split()
SIMBOLOS = {"META": ("FBUSUSD", "METAUSUSD")}  # trocou de codigo no meio
MESES = pd.period_range("2018-01", "2026-10", freq="M")
EXTRA = RAIZ / "dados" / "raw" / "acoes_extra"
DEMO = "https://external-api.demo.kalshi.co/trade-api/v2/margin/markets"
TAXA = 12e-4  # por lado
ATUAL = dict(dc=55, er=0.5, stop=2.0, trail=0, vol=True)


def simbolos(a):
    return SIMBOLOS.get(a, (f"{a}USUSD",))


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for i in range(5):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(3 * (i + 1))
        except OSError:
            time.sleep(3 * (i + 1))
    return None


def baixar():
    EXTRA.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        for n, a in enumerate(ACOES, 1):
            r = []
            for s in simbolos(a):
                r += list(pool.map(lambda m, s=s: mm.baixar_mes(s, m), MESES))
            y = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{'BRK-B' if a == 'BRKB' else a}"
                    "?range=10y&interval=1mo&events=split")
            sp = ((y or {}).get("chart", {}).get("result") or [{}])[0].get("events", {}).get("splits", {})
            now = int(time.time())
            k = get(f"{DEMO}/{assets.ticker(a)}/candlesticks?period_interval=60&start_ts={now - 14 * 86400}&end_ts={now}")
            (EXTRA / f"{a}.json").write_text(json.dumps(
                {"splits": [[v["date"], v["numerator"], v["denominator"]] for v in sp.values()],
                 "velas": (k or {}).get("candlesticks", []), "yahoo_ok": bool(y)}))
            print(f"{n:>3}/{len(ACOES)} {a:<6} ok {r.count('ok'):>3} | ausente {r.count('ausente'):>3} | erro "
                  f"{r.count('erro'):>3}", flush=True)


def carregar(a):
    """Velas com os desdobramentos corrigidos. So corrige quando o salto aparece mesmo na serie."""
    partes = [d for d in (mm.ler(s) for s in simbolos(a)) if d is not None and len(d)]
    if not partes:
        return None
    d = pd.concat(partes).drop_duplicates("datetime").sort_values("datetime").reset_index(drop=True)
    extra = json.loads((EXTRA / f"{a}.json").read_text())
    aplicados = []
    for ts, num, den in sorted(extra["splits"]):
        dia, razao = pd.Timestamp(ts, unit="s").normalize(), num / den
        perto = d.index[(d.datetime >= dia - pd.Timedelta(4, "D")) & (d.datetime <= dia + pd.Timedelta(4, "D")) & (d.index > 0)]
        if not len(perto):
            continue
        salto = d.close.to_numpy()[perto - 1] / d.open.to_numpy()[perto]
        erro = np.abs(np.log(salto / razao))
        if erro.min() < min(0.12, abs(np.log(razao)) / 2):
            i = perto[int(erro.argmin())]
            d.loc[: i - 1, ["open", "high", "low", "close"]] /= razao
            aplicados.append((str(dia.date()), f"{num:g}:{den:g}"))
    d.attrs = {"splits": aplicados, "velas_kalshi": extra["velas"]}
    return d


def spread(velas):
    v = []
    for c in velas:
        t = pd.Timestamp(c["end_period_ts"], unit="s")
        try:
            bid, ask = float(c["bid"]["close"]), float(c["ask"]["close"])
        except (KeyError, TypeError, ValueError):
            continue
        if t.weekday() < 5 and 15 <= t.hour <= 20 and 0 < bid < ask < bid * 1.1:
            v.append((ask - bid) / ((ask + bid) / 2))
    return float(np.median(v)) if len(v) >= 10 else None


def universo():
    dados, fora = {}, {}
    for a in ACOES:
        d = carregar(a)
        if d is None:
            fora[a] = "sem dado"
        elif (d.datetime.max() - d.datetime.min()).days < 3 * 365:
            fora[a] = "menos de 3 anos"
        elif (d.datetime.diff().dt.days > 20).any():
            fora[a] = "buraco de dados >20 dias na fonte"
        else:
            dados[a] = d
    return dados, fora


def checar():
    dados, fora = universo()
    print(f"{len(dados)} acoes com dado; fora: {fora}")
    print("desdobramentos corrigidos:", {a: d.attrs["splits"] for a, d in dados.items() if d.attrs["splits"]})
    for a, d in dados.items():
        salto = d.open / d.close.shift() - 1
        dias = d.datetime.diff().dt.days
        for i in d.index[salto.abs() > 0.35]:
            print(f"  salto {a:<6} {d.datetime[i]} {salto[i] * 100:+.0f}% ({dias[i]:.0f} dias sem vela)")
        for i in d.index[dias > 20]:
            print(f"  buraco {a:<6} {d.datetime[i - 1].date()} -> {d.datetime[i].date()}")
    sem = [a for a, d in dados.items() if spread(d.attrs["velas_kalshi"]) is None]
    print("sem spread proprio (usa a mediana das outras):", sem)


def simular(sim, d):
    """Trades com o peso do robo (mediana de 300 barras) e o retorno de cada barra marcado a mercado."""
    tr = sim.simulate(d, ATUAL)
    ind = sim.tf.add_indicators(d, donchian_period=ATUAL["dc"])
    apct = ind.atr / ind.close
    razao = (apct.rolling(300, min_periods=1).median() / apct).clip(0.5, 2.0).fillna(1.0).to_numpy()
    t, o, c = d.datetime.to_numpy(), d.open.to_numpy(), d.close.to_numpy()
    i0 = np.searchsorted(t, tr.t0.to_numpy())
    i1 = np.searchsorted(t, tr.t1.to_numpy())
    w = razao[np.clip(i0 - 1, 0, None)]
    unit = tr.bruto.to_numpy() / tr.w.to_numpy()
    barra = np.zeros(len(d))
    for k in range(len(tr)):
        e, s = o[i0[k]], tr.s.iat[k]
        caminho = np.concatenate([[e], c[i0[k]:i1[k]], [e * (1 + unit[k] * s)]])
        barra[i0[k]:i1[k] + 1] += s * w[k] * np.diff(caminho) / e
    return tr.assign(w=w, bruto=unit * w, i1=i1), barra


def nw(y, x, lags=10):
    X = np.column_stack([np.ones(len(x)), x])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    u = X * (y - X @ beta)[:, None]
    S = u.T @ u
    for q in range(1, lags + 1):
        G = u[q:].T @ u[:-q]
        S += (1 - q / (lags + 1)) * (G + G.T)
    inv = np.linalg.inv(X.T @ X)
    return beta, beta / np.sqrt(np.diag(inv @ S @ inv))


def resumo(x):
    q = x.cumsum()
    return (f"retorno {q.iloc[-1] * 100:+7.1f}% | Sharpe {x.mean() / x.std() * np.sqrt(252):5.2f} | "
            f"maior queda {(q - q.cummax().clip(lower=0)).min() * 100:6.1f}%")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "baixar":
        return baixar()
    if cmd == "checar":
        return checar()
    sys.argv = sys.argv[:1]  # o tune le sys.argv ao ser importado
    import sim

    dados, fora = universo()
    sp = {a: spread(d.attrs["velas_kalshi"]) for a, d in dados.items()}
    mediana = float(np.median([v for v in sp.values() if v is not None]))
    sp = {a: mediana if v is None else v for a, v in sp.items()}

    trades, series, cesta = [], {}, {}
    for a, d in dados.items():
        tr, barra = simular(sim, d)
        custo = (2 * TAXA + sp[a]) * tr.w.to_numpy()
        horas = (pd.to_datetime(tr.t1) - pd.to_datetime(tr.t0)).dt.total_seconds().to_numpy() / 3600
        fund = -0.05 * tr.w.to_numpy() * horas / 8760
        dia = d.datetime.dt.floor("D")
        cols = {"sem": barra.copy()}
        for nome, ajuste in (("liq", -custo), ("dobro", -2 * custo), ("comfund", -custo + fund)):
            x = barra.copy()
            np.add.at(x, tr.i1.to_numpy(), ajuste)
            cols[nome] = x
        cols["comprado"], cols["vendido"] = np.zeros(len(d)), np.zeros(len(d))
        for lado, nome in ((1, "comprado"), (-1, "vendido")):
            m = tr.s.to_numpy() == lado
            np.add.at(cols[nome], tr.i1.to_numpy()[m], (tr.bruto.to_numpy() - custo)[m])
        series[a] = pd.DataFrame(cols, index=dia).groupby(level=0).sum()
        cesta[a] = d.groupby(dia).close.last().pct_change()
        trades.append(tr.assign(ativo=a, liq=tr.bruto - custo, custo=custo,
                                dia=pd.to_datetime(tr.t1).dt.floor("D")))

    tr = pd.concat(trades, ignore_index=True)
    dias = pd.DatetimeIndex(sorted(set().union(*[s.index for s in series.values()])))
    vivos = pd.DataFrame({a: pd.Series(True, s.index).reindex(dias[(dias >= s.index[0]) & (dias <= s.index[-1])],
                                                              fill_value=True) for a, s in series.items()}).reindex(dias)
    n = vivos.notna().sum(axis=1)
    port = {c: sum(s[c].reindex(dias, fill_value=0.0) for s in series.values()) / n
            for c in ("sem", "liq", "dobro", "comfund", "comprado", "vendido")}
    ret = pd.DataFrame(cesta).reindex(dias)
    bh = ret.mean(axis=1).fillna(0.0)
    y = port["liq"]

    print(f"{len(dados)} acoes, {len(tr)} trades, {dias[0].date()} a {dias[-1].date()}; fora: {fora}")
    print(f"por trade (bps): bruto {tr.bruto.mean() * 1e4:+.1f}, custo {tr.custo.mean() * 1e4:.1f}, acerto "
          f"{(tr.liq > 0).mean():.0%}; spread mediano {mediana * 1e4:.1f} bps")
    for rot, c in (("total", "liq"), ("sem custo", "sem"), ("custo dobrado", "dobro"), ("funding 5% aa", "comfund"),
                   ("so compras", "comprado"), ("so vendas", "vendido")):
        print(f"{rot:<15} {resumo(port[c])}")
    print(f"{'cesta mantida':<15} {resumo(bh)}")
    anos = y.groupby(y.index.year).sum()
    for ano, x in y.groupby(y.index.year):
        print(f"{ano}            {resumo(x)}")
    beta, t = nw(y.to_numpy(), bh.to_numpy())
    print(f"\nalfa contra a cesta {beta[0] * 252 * 100:+.1f}% a.a. (t = {t[0]:.2f}), beta {beta[1]:+.2f}")
    ordem = (tr.liq / n.reindex(tr.dia).to_numpy()).sort_values(ascending=False)
    print("sem os melhores trades: " + ", ".join(f"{k}: {ordem.iloc[k:].sum() * 100:+.1f}%" for k in (5, 16, 50)))
    g = tr.groupby("ativo").liq.sum()
    print(f"acoes positivas sozinhas: {(g > 0).sum()} de {len(g)}; melhores {g.nlargest(5).round(2).to_dict()}; "
          f"piores {g.nsmallest(5).round(2).to_dict()}")
    print(f"PSR {probabilistic_sharpe_ratio(y):.3f} | DSR com 64 tentativas {deflated_sharpe_ratio(y, 64):.3f}")
    sharpe = y.mean() / y.std() * np.sqrt(252)
    ok = [y.sum() > 0, sharpe >= 0.5, (anos > 0).sum() > len(anos) / 2, ordem.iloc[5:].sum() > 0,
          port["dobro"].sum() > 0, beta[0] > 0 and t[0] > 2]
    print("criterio (1..6):", ["sim" if p else "NAO" for p in ok], "->", "PASSA" if all(ok) else "NAO PASSA")


if __name__ == "__main__":
    main()
