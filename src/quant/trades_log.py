"""Historico de trades fechados (``trades.csv``): colunas e gravacao.

``estrategia`` diz qual regra abriu o trade (``trend_1h``, ``ia``, ``manual`` ...), para medir cada uma separada.
Arquivos antigos (8 colunas, sem ``estrategia``) continuam validos: ``append`` escreve so as colunas que o cabecalho do
arquivo ja tem, entao nada desalinha. Para ganhar a coluna nos trades antigos use ``python -m quant.trades_log
CAMINHO --migrar`` (com o robo parado; faz copia antes).
"""
from __future__ import annotations

import csv
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ["ts", "origem", "side", "qty", "entrada", "saida", "pnl", "motivo", "estrategia",
          "slip_entrada_bps", "slip_saida_bps", "taxa"]
LEGADO = "legado"  # trades gravados antes da coluna existir


def slip_bps(side: int, fill: float, ref: float | None, *, entering: bool) -> str:
    """Quanto o preco executado ficou pior que o pretendido, em bps (positivo = custo; negativo = melhorou).

    Entrada: comprar acima ou vender abaixo do pretendido custa. Saida: o inverso. Sem ``ref`` devolve ``""``."""
    if not ref or ref <= 0 or not fill:
        return ""
    s = side * (fill - ref) / ref * 1e4
    return f"{(s if entering else -s):.2f}"


def append(path: Path, row: dict) -> None:
    """Acrescenta uma linha ``{coluna: valor}``. Arquivo novo ganha todas as colunas; o antigo segue o dele."""
    path = Path(path)
    cols = FIELDS
    if path.exists() and path.stat().st_size > 0:
        with path.open(newline="") as f:
            cols = next(csv.reader(f), None) or FIELDS
        new = False
    else:
        new = True
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(FIELDS)
        w.writerow([row.get(c, "") for c in cols])


def migrate(path: Path) -> int:
    """Adiciona a coluna ``estrategia`` (``legado`` nas linhas antigas). Devolve quantas linhas mudaram."""
    path = Path(path)
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
        cols = list(rows[0].keys()) if rows else None
    if cols is not None and "estrategia" in cols:
        return 0
    copia = path.with_name(f"{path.name}.antes-estrategia-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}")
    shutil.copy2(path, copia)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            r["estrategia"] = LEGADO
            w.writerow(r)
    tmp.replace(path)
    return len(rows)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] != "--migrar":
        raise SystemExit("uso: python -m quant.trades_log CAMINHO --migrar")
    print(f"{migrate(Path(sys.argv[1]))} linhas migradas")
