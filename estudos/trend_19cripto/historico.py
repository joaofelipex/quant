"""Teste fora da amostra para tras: a configuracao que roda na demo (canal 55, ER 0,5, stop 2 ATR, sem trailing, tamanho
por volatilidade), sem mudar nada, de 2020-01 ate a vespera dos dados usados para escolhe-la (2024-11-25). Custo de
35 bps ida e volta e funding da Binance.

Criterio fixado antes de rodar: passa se (1) o resultado liquido total for positivo, (2) o Sharpe diario for >= 0,5,
(3) a maioria dos anos for positiva e (4) continuar positivo sem os 5 melhores trades.

Cada moeda recebe 1/N do capital, N = moedas que ja existiam naquele dia (sem reinvestir). As 19 sao as que existem
hoje, o que favorece o resultado (vies de sobrevivencia).

Uso:  python historico.py baixar     # data.binance.vision -> dados/raw/binance/hist_2020/
      python historico.py
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))
from quant.data import fetch_binance, fetch_funding  # noqa: E402
from quant.validation import deflated_sharpe_ratio, probabilistic_sharpe_ratio  # noqa: E402

HIST = RAIZ / "dados" / "raw" / "binance" / "hist_2020"
INICIO, CORTE = "2020-01-01", "2024-11-25"
ATUAL = dict(dc=55, er=0.5, stop=2.0, trail=0, vol=True)
COST = 0.0035


def baixar(coins):
    HIST.mkdir(parents=True, exist_ok=True)
    meses = fetch_binance.month_range("2020-01", "2024-11")
    with ThreadPoolExecutor(8) as pool:
        for c in coins:
            s = f"{c}USDT"
            for nome, fn in (("1h", lambda m, s=s: fetch_binance.fetch_month(s, "1h", m)),
                             ("funding", lambda m, s=s: fetch_funding.fetch_month(s, m))):
                partes = [d for d in pool.map(fn, meses) if d is not None]
                if not partes:
                    print(s, nome, "nada disponivel")
                    continue
                d = pd.concat(partes).drop_duplicates("datetime").sort_values("datetime")
                d.to_csv(HIST / f"{s}_{nome}.csv", index=False)
                print(f"{s} {nome}: {len(d)} linhas desde {d.datetime.min().date()} ({len(partes)} meses)", flush=True)


def ler(path):
    d = pd.read_csv(path)
    d["datetime"] = pd.to_datetime(d.datetime, utc=True, format="ISO8601").dt.tz_localize(None)
    return d[(d.datetime >= INICIO) & (d.datetime < CORTE)].sort_values("datetime").reset_index(drop=True)


def main():
    args, sys.argv = sys.argv[1:], sys.argv[:1]  # o tune le sys.argv ao ser importado
    from sim import funding_of, simulate
    from tune import COINS

    if args == ["baixar"]:
        return baixar(COINS)
    dias = pd.date_range(INICIO, pd.Timestamp(CORTE) - pd.Timedelta(1, "D"))
    trades, vivos, preco = [], pd.DataFrame(index=dias), pd.DataFrame(index=dias)
    for c in COINS:
        path = HIST / f"{c}USDT_1h.csv"
        if not path.exists():
            continue
        d = ler(path)
        if len(d) < 24 * 60:  # menos de 60 dias antes do corte
            continue
        f = ler(HIST / f"{c}USDT_funding.csv")
        vivos[c] = (dias >= d.datetime.min().floor("D")) & (dias <= d.datetime.max())
        preco[c] = d.set_index("datetime").close.resample("1D").last().reindex(dias)
        tr = simulate(d, ATUAL)
        trades.append(tr.assign(fund=funding_of(tr, f), c=c))
    tr = pd.concat(trades, ignore_index=True)
    n = vivos.sum(axis=1)
    tr["liq"] = tr.bruto - COST * tr.w + tr.fund
    tr["dia"] = pd.to_datetime(tr.t1).dt.floor("D")
    tr["ret"] = tr.liq / n.reindex(tr.dia).to_numpy()  # fracao do capital total
    diario = tr.groupby("dia").ret.sum().reindex(dias, fill_value=0.0)

    def resumo(x):
        q = x.cumsum()
        return (f"retorno {q.iloc[-1] * 100:+7.1f}% | Sharpe {x.mean() / x.std() * np.sqrt(365):5.2f} | "
                f"maior queda {(q - q.cummax().clip(lower=0)).min() * 100:6.1f}%")

    print(f"{INICIO} -> {CORTE}: {len(tr)} trades, {len(trades)} moedas ({n.min()} a {n.max()} ao mesmo tempo)")
    print(f"por trade (bps): bruto {tr.bruto.mean() * 1e4:+.1f}, custo {-(COST * tr.w).mean() * 1e4:+.1f}, "
          f"funding {tr.fund.mean() * 1e4:+.1f}, acerto {(tr.liq > 0).mean():.0%}")
    print(f"\ntotal        {resumo(diario)}")
    bh = preco.pct_change(fill_method=None).mean(axis=1).fillna(0)
    print(f"comprar e segurar (rebalanceado, sem custo)  {resumo(bh)}\n")
    for ano, x in diario.groupby(diario.index.year):
        t = tr[tr.dia.dt.year == ano]
        print(f"{ano}         {resumo(x)} | {len(t):>4} trades, {vivos[vivos.index.year == ano].any().sum()} moedas")
    print()
    for lado, nome in ((1, "so comprado"), (-1, "so vendido")):
        x = tr[tr.s == lado].groupby("dia").ret.sum().reindex(dias, fill_value=0.0)
        print(f"{nome:<12} {resumo(x)}")
    for nome, custo, fund in (("sem custo", 0.0, 1), ("custo 55 bps", 0.0055, 1), ("custo 70 bps", 0.0070, 1)):
        liq = (tr.bruto - custo * tr.w + fund * tr.fund) / n.reindex(tr.dia).to_numpy()
        print(f"{nome:<12} {resumo(liq.groupby(tr.dia).sum().reindex(dias, fill_value=0.0))}")
    ordem = tr.ret.sort_values(ascending=False)
    print("\nsem os melhores trades: " + ", ".join(f"{k}: {ordem.iloc[k:].sum() * 100:+.1f}%" for k in (5, 16, 50)))
    mes = diario.resample("MS").sum()
    print(f"meses negativos {(mes < 0).sum()} de {len(mes)}; 3 melhores: "
          + ", ".join(f"{d:%Y-%m} {v * 100:+.0f}%" for d, v in mes.sort_values(ascending=False).head(3).items()))
    print(f"sem o melhor mes: {(mes.sum() - mes.max()) * 100:+.1f}%")
    # bootstrap em blocos de um mes: chance de a media mensal ser <= 0
    rng = np.random.default_rng(0)
    medias = rng.choice(mes.to_numpy(), (20000, len(mes))).mean(axis=1)
    print(f"bootstrap por mes: P(media <= 0) = {(medias <= 0).mean():.1%}")
    print(f"PSR(SR>0) {probabilistic_sharpe_ratio(diario):.3f} | DSR com 64 tentativas "
          f"{deflated_sharpe_ratio(diario, 64):.3f}")
    x = diario[diario.index >= "2022-01-01"]
    print(f"so 2022-2024: {resumo(x)}")


if __name__ == "__main__":
    main()
