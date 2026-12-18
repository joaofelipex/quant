"""Custo real por trade, medido no ``trades.csv``: slippage de entrada e de saida + taxas, em bps do valor negociado.

    python -m quant.custo /var/lib/quant/trades.csv [--por ativo]

So entram trades com custo medido (colunas ``slip_*_bps`` e ``taxa`` preenchidas; trades antigos ficam de fora).
Compara com o custo SUPOSTO nos estudos (``SUPOSTO_BPS``), que e o numero que decide se uma regra paga ou nao.
"""
from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

SUPOSTO_BPS = 35.0  # 12 + 12 de taxa a mercado + ~10 de spread (estudos/trend_19cripto/custo_real.py)


def _f(x: str | None) -> float | None:
    try:
        return float(x) if x not in (None, "") else None
    except ValueError:
        return None


def medir(rows: list[dict], por: str = "estrategia") -> dict[str, dict]:
    """``{grupo: {n, slip_entrada, slip_saida, taxa, total}}`` em bps (medianas); so trades com custo medido."""
    grupos: dict[str, list[tuple[float, float, float]]] = {}
    for r in rows:
        se, ss, taxa = _f(r.get("slip_entrada_bps")), _f(r.get("slip_saida_bps")), _f(r.get("taxa"))
        qty, entrada = _f(r.get("qty")), _f(r.get("entrada"))
        if None in (se, ss, taxa, qty, entrada) or not qty or not entrada:
            continue
        chave = r.get("estrategia") or "legado" if por == "estrategia" else (r.get("origem", "").split(":")[-1] or "?")
        grupos.setdefault(chave, []).append((se, ss, taxa / (qty * entrada) * 1e4))
    out = {}
    for g, v in grupos.items():
        med = [statistics.median(x[i] for x in v) for i in range(3)]
        out[g] = {"n": len(v), "slip_entrada": med[0], "slip_saida": med[1], "taxa": med[2],
                  "total": statistics.median(sum(x) for x in v)}
    return out


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        raise SystemExit("uso: python -m quant.custo CAMINHO [--por ativo]")
    with Path(args[0]).open(newline="") as f:
        rows = list(csv.DictReader(f))
    res = medir(rows, "ativo" if "--por" in args and "ativo" in args else "estrategia")
    if not res:
        print("nenhum trade com custo medido ainda (so trades gravados depois desta versao do robo entram)")
        return 0
    print(f"{'grupo':<22}{'n':>5}{'slip ent':>10}{'slip sai':>10}{'taxa':>8}{'total':>8}   (bps, medianas)")
    for g, m in sorted(res.items()):
        print(f"{g:<22}{m['n']:>5}{m['slip_entrada']:>10.1f}{m['slip_saida']:>10.1f}{m['taxa']:>8.1f}{m['total']:>8.1f}")
    print(f"custo suposto nos estudos: {SUPOSTO_BPS:.0f} bps ida e volta; acima disso a regra rende menos que o estudo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
