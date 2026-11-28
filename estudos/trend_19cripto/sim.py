"""Simulacao do trend_follow com lado e peso por trade, e o funding de cada um (usada por custo_real e historico)."""
import numpy as np
import pandas as pd
import tune

tf = tune.tf


def simulate(df, p, passa=None, rng=None):
    """Como ``tune.simulate``, mas devolve lado e peso de cada trade e aceita a porta de entrada aleatoria."""
    d = tf.add_indicators(df, donchian_period=p["dc"])
    d = tf.generate_signals(d, session_start="00:00", session_end="23:59", er_threshold=p["er"])
    o, h, lo, c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    sig, atr, t = d["signal"].to_numpy(int), d["atr"].to_numpy(float), d["datetime"].to_numpy()
    apct = atr / c
    ref = np.nanmedian(apct)
    trades, pos, pend = [], None, None
    for j in range(len(d)):
        if pend is not None:
            if pos is None:
                w = float(np.clip(ref / pend[2], 0.5, 2.0)) if p["vol"] and pend[2] > 0 else 1.0
                pos = {"s": pend[0], "e": o[j], "stop": o[j] - pend[0] * pend[1], "dist": pend[1], "t0": t[j], "w": w,
                       "ext": o[j]}
            elif pend[0] == -pos["s"] and pend[1] == 0:
                trades.append((pos["t0"], t[j], pos["s"], pos["w"], (o[j] / pos["e"] - 1) * pos["s"] * pos["w"]))
                pos = None
            pend = None
        if pos is not None:
            s = pos["s"]
            if (lo[j] <= pos["stop"]) if s == 1 else (h[j] >= pos["stop"]):
                px = min(o[j], pos["stop"]) if s == 1 else max(o[j], pos["stop"])
                trades.append((pos["t0"], t[j], s, pos["w"], (px / pos["e"] - 1) * s * pos["w"]))
                pos = None
            elif p["trail"] > 0:
                pos["ext"] = max(pos["ext"], h[j]) if s == 1 else min(pos["ext"], lo[j])
                nstop = pos["ext"] - s * p["trail"] * pos["dist"] / p["stop"]
                pos["stop"] = max(pos["stop"], nstop) if s == 1 else min(pos["stop"], nstop)
        if sig[j] != 0 and np.isfinite(atr[j]) and atr[j] > 0:
            if pos is None:
                if passa is None or rng.random() < passa[0 if sig[j] > 0 else 1]:  # o robo reconfere a cada barra
                    pend = (int(sig[j]), p["stop"] * atr[j], apct[j])
            elif sig[j] == -pos["s"]:
                pend = (int(sig[j]), 0, 0)
    return pd.DataFrame(trades, columns=["t0", "t1", "s", "w", "bruto"])


def funding_of(tr, f):
    """Funding de cada trade (fracao do capital): -lado x peso x soma das taxas com a posicao aberta."""
    ft = f.datetime.to_numpy("datetime64[ns]")
    cum = np.concatenate([[0.0], np.cumsum(f.funding_rate.to_numpy())])
    a = np.searchsorted(ft, tr.t0.to_numpy("datetime64[ns]"), side="right")
    b = np.searchsorted(ft, tr.t1.to_numpy("datetime64[ns]"), side="right")
    return -tr.s.to_numpy() * tr.w.to_numpy() * (cum[b] - cum[a])
