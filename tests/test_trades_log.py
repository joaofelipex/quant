import csv

from quant import control, trades_log


def linha(estrategia="trend_1h", pnl="0.5"):
    return {"ts": "2026-12-18 10:00:00", "origem": "kalshi/testnet:BTC", "side": 1, "qty": "1", "entrada": "100",
            "saida": "101", "pnl": pnl, "motivo": "stop", "estrategia": estrategia}


def test_arquivo_novo_nasce_com_todas_as_colunas(tmp_path):
    p = tmp_path / "t.csv"
    trades_log.append(p, linha())
    rows = list(csv.DictReader(p.open()))
    assert list(rows[0]) == trades_log.FIELDS and rows[0]["estrategia"] == "trend_1h"


def test_arquivo_antigo_de_8_colunas_nao_desalinha(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("ts,origem,side,qty,entrada,saida,pnl,motivo\n2026-12-01,k:A,1,1,1,2,0.1,stop\n")
    trades_log.append(p, linha())
    rows = list(csv.DictReader(p.open()))
    assert len(rows) == 2 and None not in rows[1] and rows[1]["pnl"] == "0.5" and "estrategia" not in rows[1]


def test_migrar_marca_o_antigo_como_legado_e_faz_copia(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("ts,origem,side,qty,entrada,saida,pnl,motivo\n2026-12-01,k:A,1,1,1,2,0.1,stop\n")
    assert trades_log.migrate(p) == 1
    rows = list(csv.DictReader(p.open()))
    assert rows[0]["estrategia"] == "legado" and list(rows[0]) == trades_log.FIELDS
    assert len(list(tmp_path.glob("t.csv.antes-estrategia-*"))) == 1
    assert trades_log.migrate(p) == 0  # ja migrado: nao faz nada


def test_resumo_separa_por_estrategia(tmp_path):
    p = tmp_path / "t.csv"
    trades_log.append(p, linha("trend_1h", "0.5"))
    trades_log.append(p, linha("ia", "-0.2"))
    trades_log.append(p, linha("trend_1h", "-0.1"))
    s = control.trades_summary(p)
    assert s["por_estrategia"] == {"trend_1h": {"trades": 2, "wins": 1, "pnl": 0.4},
                                   "ia": {"trades": 1, "wins": 0, "pnl": -0.2}}
