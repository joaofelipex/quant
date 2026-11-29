"""O trend_follow da demo (sem ajustes) em metais, indices e cambio. Desenho e criterio no README, registrados antes.

Uso:  python multimercado.py baixar     # datafeed.dukascopy.com -> dados/raw/dukascopy/ (um .bi5 por mercado e mes)
      python multimercado.py
"""
import lzma
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
CRIPTO = AQUI.parent / "trend_19cripto"
sys.path[:0] = [str(RAIZ / "src"), str(CRIPTO)]
from quant.validation import deflated_sharpe_ratio, probabilistic_sharpe_ratio  # noqa: E402

DUKA = RAIZ / "dados" / "raw" / "dukascopy"
KALSHI = RAIZ / "dados" / "raw" / "kalshi_h1"
BASE = "https://datafeed.dukascopy.com/datafeed"
MESES = pd.period_range("2015-01", "2026-10", freq="M")
FIM = pd.Timestamp("2026-11-01")
TAXA = {"cambio": 1.8e-4, "indices": 0.72e-4, "metais": 0.72e-4}  # por lado, a mercado
MERCADOS = {  # id na Kalshi: (simbolo na Dukascopy, classe)
    **{s: (s, "cambio") for s in ("AUDUSD", "EURCHF", "EURUSD", "GBPUSD", "USDCAD", "USDJPY")},
    "US500": ("USA500IDXUSD", "indices"), "USTECH100": ("USATECHIDXUSD", "indices"),
    "US2000": ("USSC2000IDXUSD", "indices"), "GERMANY": ("DEUIDXEUR", "indices"), "CHINA": ("CHIIDXUSD", "indices"),
    "GOLD": ("XAUUSD", "metais"), "SILVER": ("XAGUSD", "metais"), "PLATINUM": ("XPTCMDUSD", "metais"),
    "PALLADIUM": ("XPDCMDUSD", "metais"), "COPPER": ("COPPERCMDUSD", "metais"),
    "ALUMINUM": ("ALUMINIUMCMDUSD", "metais"),
}
VELA = np.dtype([("t", ">i4"), ("open", ">i4"), ("close", ">i4"), ("low", ">i4"), ("high", ">i4"), ("volume", ">f4")])


def baixar_mes(simbolo, mes):
    """Devolve 'ok', 'ausente' ou 'erro'. O mes na URL comeca em zero."""
    destino = DUKA / simbolo / f"{mes}.bi5"
    if destino.exists():
        return "ok"
    url = f"{BASE}/{simbolo}/{mes.year}/{mes.month - 1:02d}/BID_candles_hour_1.bi5"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for tentativa in range(6):  # a fonte responde 503 quando ha pedidos demais: espera cada vez mais
        try:
            corpo = urllib.request.urlopen(req, timeout=90).read()
            if not corpo:
                return "ausente"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(corpo)
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "ausente"
            time.sleep(5 * (tentativa + 1))
        except OSError:
            time.sleep(5 * (tentativa + 1))
    return "erro"


def baixar():
    with ThreadPoolExecutor(2) as pool:
        for ativo, (simbolo, _) in MERCADOS.items():
            r = list(pool.map(lambda m, s=simbolo: baixar_mes(s, m), MESES))
            print(f"{ativo:<10} {simbolo:<16} ok {r.count('ok'):>3} | ausente {r.count('ausente'):>3} | erro "
                  f"{r.count('erro'):>3}", flush=True)
    arquivos = list(DUKA.rglob("*.bi5"))
    print(f"{len(arquivos)} arquivos, {sum(a.stat().st_size for a in arquivos) / 1e6:.1f} MB")


def ler(simbolo):
    partes = []
    for arq in sorted((DUKA / simbolo).glob("*.bi5")):
        v = np.frombuffer(lzma.decompress(arq.read_bytes()), VELA)
        d = pd.DataFrame({k: v[k].astype(float) for k in ("open", "high", "low", "close", "volume")})
        d["datetime"] = pd.Timestamp(f"{arq.stem}-01") + pd.to_timedelta(v["t"].astype("int64"), unit="s")
        partes.append(d)
    if not partes:
        return None
    d = pd.concat(partes)
    d = d[(d.volume > 0) & (d.close > 0) & (d.datetime < FIM)]  # volume zero = mercado fechado
    return d.drop_duplicates("datetime").sort_values("datetime").reset_index(drop=True)


def spread(ativo):
    """Spread mediano e de onde veio. Sem cotacao na Kalshi de producao (mercado inativo), usa o da demo."""
    for ambiente in ("producao", "demo"):
        d = pd.read_csv(KALSHI / ambiente / f"{ativo}.csv")
        d = d[(d.bid > 0) & (d.ask > d.bid) & (d.ask < d.bid * 2)]
        if len(d):
            return float(((d.ask - d.bid) / ((d.ask + d.bid) / 2)).median()), ambiente
    raise SystemExit(f"sem spread para {ativo}")


def resumo(x):
    q = x.cumsum()
    return (f"retorno {q.iloc[-1] * 100:+7.1f}% | Sharpe {x.mean() / x.std() * np.sqrt(365):5.2f} | "
            f"maior queda {(q - q.cummax().clip(lower=0)).min() * 100:6.1f}%")


def carteira(tr, dias, n, col="liq"):
    x = tr[col] / n.reindex(tr.dia).to_numpy()
    return x.groupby(tr.dia).sum().reindex(dias, fill_value=0.0)


def cripto_diario(sim):
    """A carteira de cripto do outro estudo (35 bps e funding), 2020-01 a 2026-10, para a correlacao."""
    import tune

    series = []
    for pasta, fund_de in ((RAIZ / "dados/raw/binance/hist_2020", lambda c, p: p / f"{c}USDT_funding.csv"),
                           (RAIZ / "dados/raw/binance/h1_19", lambda c, p: p.parent / f"{c}USDT_funding.csv")):
        trades, vivos = [], {}
        for c in tune.COINS:
            path = pasta / f"{c}USDT_1h.csv"
            if not path.exists():
                continue
            d, f = pd.read_csv(path), pd.read_csv(fund_de(c, pasta))
            for t in (d, f):
                t["datetime"] = pd.to_datetime(t.datetime, utc=True, format="ISO8601").dt.tz_localize(None)
            d = d[d.datetime < FIM]
            if "hist" in pasta.name:
                d = d[d.datetime < "2024-11-25"]
            if len(d) < 24 * 60:
                continue
            d, f = d.reset_index(drop=True), f.sort_values("datetime").reset_index(drop=True)
            tr = sim.simulate(d, ATUAL)
            trades.append(tr.assign(fund=sim.funding_of(tr, f)))
            vivos[c] = pd.Series(True, pd.date_range(d.datetime.min().floor("D"), d.datetime.max().floor("D")))
        tr = pd.concat(trades, ignore_index=True)
        n = pd.DataFrame(vivos).notna().sum(axis=1)
        tr["liq"] = tr.bruto - 0.0035 * tr.w + tr.fund
        tr["dia"] = pd.to_datetime(tr.t1).dt.floor("D")
        series.append(carteira(tr, n.index, n))
    return pd.concat(series).groupby(level=0).sum()


ATUAL = dict(dc=55, er=0.5, stop=2.0, trail=0, vol=True)


def main():
    if sys.argv[1:] == ["baixar"]:
        return baixar()
    sys.argv = sys.argv[:1]  # o tune le sys.argv ao ser importado
    import sim

    dias = pd.date_range("2015-01-01", FIM - pd.Timedelta(1, "D"))
    trades, vivos, fora, so_demo = [], {}, [], []
    print(f"{'mercado':<10} {'desde':<11} {'barras':>7} {'spread':>7} {'custo':>6}  fonte (bps, ida e volta)")
    for ativo, (simbolo, classe) in MERCADOS.items():
        d = ler(simbolo)
        if d is None or (d.datetime.max() - d.datetime.min()).days < 3 * 365:
            fora.append(ativo)
            continue
        sp, fonte = spread(ativo)
        if fonte == "demo":
            so_demo.append(ativo)
        custo = 2 * TAXA[classe] + sp
        print(f"{ativo:<10} {d.datetime.min().date()!s:<11} {len(d):>7} {sp * 1e4:>7.1f} {custo * 1e4:>6.1f}  {fonte}")
        tr = sim.simulate(d, ATUAL)
        horas = (pd.to_datetime(tr.t1) - pd.to_datetime(tr.t0)).dt.total_seconds() / 3600
        trades.append(tr.assign(ativo=ativo, classe=classe, custo=custo * tr.w, fund=-0.05 * tr.w * horas / 8760))
        vivos[ativo] = pd.Series(True, pd.date_range(d.datetime.min().floor("D"), d.datetime.max().floor("D")))
    if fora:
        print("fora (sem dado ou menos de 3 anos):", ", ".join(fora))
    tr = pd.concat(trades, ignore_index=True)
    n = pd.DataFrame(vivos).reindex(dias).notna().sum(axis=1)
    tr["dia"] = pd.to_datetime(tr.t1).dt.floor("D")
    for col, valor in (("liq", tr.bruto - tr.custo), ("dobro", tr.bruto - 2 * tr.custo),
                       ("comfund", tr.bruto - tr.custo + tr.fund), ("sem", tr.bruto)):
        tr[col] = valor
    diario = carteira(tr, dias, n)

    print(f"\n{len(tr)} trades, {len(vivos)} mercados ({n[n > 0].min()} a {n.max()} ao mesmo tempo)")
    print(f"por trade (bps): bruto {tr.bruto.mean() * 1e4:+.1f}, custo {-tr.custo.mean() * 1e4:+.1f}, "
          f"acerto {(tr.liq > 0).mean():.0%}")
    print(f"\ntotal          {resumo(diario)}")
    for rot, col in (("sem custo", "sem"), ("custo dobrado", "dobro"), ("funding 5% aa", "comfund")):
        print(f"{rot:<14} {resumo(carteira(tr, dias, n, col))}")
    print()
    for ano, x in diario.groupby(diario.index.year):
        print(f"{ano}           {resumo(x)} | {(tr.dia.dt.year == ano).sum():>5} trades")
    print("\npor classe (capital dividido dentro da classe):")
    for classe in TAXA:
        t = tr[tr.classe == classe]
        da_classe = pd.DataFrame({a: s for a, s in vivos.items() if MERCADOS[a][1] == classe})
        nc = da_classe.reindex(dias).notna().sum(axis=1)
        print(f"{classe:<14} {resumo(carteira(t, dias, nc))} | bruto {t.bruto.mean() * 1e4:+.1f} bps, custo "
              f"{t.custo.mean() * 1e4:.1f}, {len(t)} trades")
    print("\npor mercado (retorno somado, capital inteiro nele):")
    g = tr.groupby("ativo").agg(liq=("liq", "sum"), sem=("sem", "sum"), n=("liq", "size"))
    for a, r in g.sort_values("liq", ascending=False).iterrows():
        print(f"  {a:<10} {r.liq * 100:+7.1f}% (sem custo {r['sem'] * 100:+7.1f}%) {int(r.n):>5} trades")
    ordem = (tr.liq / n.reindex(tr.dia).to_numpy()).sort_values(ascending=False)
    print("\nsem os melhores trades: " + ", ".join(f"{k}: {ordem.iloc[k:].sum() * 100:+.1f}%" for k in (5, 16, 50)))
    anos = diario.groupby(diario.index.year).sum()
    mes = diario.resample("MS").sum()
    rng = np.random.default_rng(0)
    medias = rng.choice(mes.to_numpy(), (20000, len(mes))).mean(axis=1)
    print(f"anos positivos {(anos > 0).sum()} de {len(anos)}; meses negativos {(mes < 0).sum()} de {len(mes)}; "
          f"bootstrap P(media <= 0) = {(medias <= 0).mean():.1%}")
    print(f"PSR(SR>0) {probabilistic_sharpe_ratio(diario):.3f} | DSR com 64 tentativas "
          f"{deflated_sharpe_ratio(diario, 64):.3f}")
    sharpe = diario.mean() / diario.std() * np.sqrt(365)
    passou = [diario.sum() > 0, sharpe >= 0.5, (anos > 0).sum() > len(anos) / 2, ordem.iloc[5:].sum() > 0,
              carteira(tr, dias, n, "dobro").sum() > 0]
    print("criterio (1..5):", ["sim" if p else "NAO" for p in passou], "->", "PASSA" if all(passou) else "NAO PASSA")

    prod = [a for a in vivos if a not in so_demo]
    t = tr[tr.ativo.isin(prod)]
    np_ = pd.DataFrame({a: vivos[a] for a in prod}).reindex(dias).notna().sum(axis=1)
    print(f"\nso os {len(prod)} mercados com cotacao na producao: {', '.join(prod)}")
    for rot, col in (("total", "liq"), ("sem custo", "sem"), ("custo dobrado", "dobro")):
        print(f"{rot:<14} {resumo(carteira(t, dias, np_, col))}")

    cr = cripto_diario(sim)
    ambos = pd.concat([cr, diario], axis=1, keys=["cripto", "outros"]).loc["2020-01-01":"2026-10-31"].dropna()
    sem_mes = ambos.resample("MS").sum()
    print(f"\ncorrelacao com a carteira de cripto, 2020-2026: diaria {ambos.corr().iloc[0, 1]:+.2f}, mensal "
          f"{sem_mes.corr().iloc[0, 1]:+.2f}")
    for rot, x in (("so cripto", ambos.cripto), ("so outros", ambos.outros), ("meio a meio", ambos.mean(axis=1))):
        print(f"  {rot:<12} {resumo(x)}")


if __name__ == "__main__":
    main()
