import csv

import pytest

from quant import custo, trades_log


def test_slip_bps_sinais():
    # compra a 100,10 quando queria 100: custo de 10 bps na entrada
    assert trades_log.slip_bps(1, 100.10, 100.0, entering=True) == "10.00"
    # venda (fechando a compra) a 99,90 quando queria 100: custo de 10 bps na saida
    assert trades_log.slip_bps(1, 99.90, 100.0, entering=False) == "10.00"
    # vendido: entra abaixo do pretendido (custo) e sai abaixo (ganho, negativo)
    assert trades_log.slip_bps(-1, 99.90, 100.0, entering=True) == "10.00"
    assert trades_log.slip_bps(-1, 99.90, 100.0, entering=False) == "-10.00"
    assert trades_log.slip_bps(1, 100.0, None, entering=True) == ""


def test_medir_ignora_trade_sem_custo_medido(tmp_path):
    p = tmp_path / "t.csv"
    base = {"ts": "x", "origem": "kalshi/testnet:BTC", "side": 1, "qty": "2", "entrada": "100", "saida": "101",
            "pnl": "1", "motivo": "stop"}
    trades_log.append(p, {**base, "estrategia": "trend_1h", "slip_entrada_bps": "4", "slip_saida_bps": "6",
                          "taxa": "0.48"})  # 0,48 / (2 x 100) = 24 bps
    trades_log.append(p, {**base, "estrategia": "trend_1h"})  # sem medida
    res = custo.medir(list(csv.DictReader(p.open())))
    assert res["trend_1h"]["n"] == 1
    assert res["trend_1h"]["taxa"] == pytest.approx(24.0)
    assert res["trend_1h"]["total"] == pytest.approx(34.0)


def test_agrupa_por_ativo(tmp_path):
    p = tmp_path / "t.csv"
    for ativo, s in (("BTC", "2"), ("ETH", "8")):
        trades_log.append(p, {"ts": "x", "origem": f"kalshi/testnet:{ativo}", "side": 1, "qty": "1", "entrada": "100",
                              "saida": "101", "pnl": "1", "motivo": "m", "estrategia": "trend_1h",
                              "slip_entrada_bps": s, "slip_saida_bps": "0", "taxa": "0"})
    res = custo.medir(list(csv.DictReader(p.open())), "ativo")
    assert set(res) == {"BTC", "ETH"} and res["ETH"]["slip_entrada"] == 8
