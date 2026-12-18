"""Resultado real das saidas feitas pela corretora e trava geral por perda anormal."""
import csv

import pytest
from test_kalshi import FakeHttp, Resp
from test_live_robustez import ENTRY_ROWS, StopExecutor, build

from quant import agent, alerts, control, observ
from quant.live import ANOMALY_FILE
from quant.live.kalshi import KalshiPerpsExecutor
from quant.live.models import Exit


class BrokerExecutor(StopExecutor):
    """Paper cuja 'corretora' fecha a posicao sozinha e informa o que executou."""

    def __init__(self, result=None, error=None):
        super().__init__()
        self.result, self.error, self.asked = result, error, None

    def exit_result(self, side, qty, since=None):
        self.asked = (side, qty, since)
        if self.error:
            raise self.error
        return self.result


def closed_by_broker(tmp_path, ex):
    """Entra a 100 (stop 80, risco 20), a corretora fecha, e o runner percebe na barra seguinte."""
    r, feed, risk = build(tmp_path, ENTRY_ROWS, {4: 1}, ex)
    r.trades_path, r.anomaly_file = tmp_path / "trades.csv", tmp_path / ANOMALY_FILE
    assert r.step() == "entrada"
    ex._pos = None
    feed.rows.append((100, 101, 99, 100))
    r.signals = lambda bars, f=r.signals: f(bars).assign(signal=0)
    r.step()
    with r.trades_path.open(newline="") as f:
        trade = list(csv.DictReader(f))[-1]
    return r, risk, trade


def test_saida_pela_corretora_usa_o_resultado_executado(tmp_path):
    ex = BrokerExecutor(Exit(price=68.0, gross=-32.0, fee=0.5, by_stop=True))
    r, risk, trade = closed_by_broker(tmp_path, ex)
    assert float(trade["pnl"]) == pytest.approx(-32.5) and float(trade["saida"]) == 68.0
    assert trade["motivo"] == "stop da corretora"
    assert risk.state()["pnl"] == pytest.approx(-32.5)  # a trava diaria ve a perda inteira
    side, qty, since = ex.asked
    assert (side, qty) == (1, 1.0) and since > 0
    assert not r.anomaly_file.exists()  # 32 < 3 x 20


def test_stop_da_corretora_registra_slippage_e_taxa(tmp_path):
    ex = BrokerExecutor(Exit(price=68.0, gross=-32.0, fee=0.5, by_stop=True))
    _, _, trade = closed_by_broker(tmp_path, ex)
    assert float(trade["slip_saida_bps"]) == pytest.approx(1500.0)  # stop em 80, executado em 68
    assert trade["slip_entrada_bps"] != "" and float(trade["taxa"]) >= 0.5
    assert trade["estrategia"] == "trend_1h"


def test_saida_estimada_nao_inventa_custo(tmp_path):
    _, _, trade = closed_by_broker(tmp_path, BrokerExecutor(None))
    assert trade["slip_saida_bps"] == "" and trade["taxa"] == ""


def test_fechamento_que_nao_foi_stop_diz_isso(tmp_path):
    _, _, trade = closed_by_broker(tmp_path, BrokerExecutor(Exit(110.0, 10.0, 0.0, by_stop=False)))
    assert trade["motivo"] == "fechada fora do runner" and float(trade["pnl"]) == pytest.approx(10.0)


@pytest.mark.parametrize("ex", [BrokerExecutor(None), BrokerExecutor(error=ConnectionError("rede"))])
def test_sem_execucoes_estima_pelo_stop(tmp_path, ex):
    _, _, trade = closed_by_broker(tmp_path, ex)
    assert trade["motivo"] == "stop da corretora (estimado)" and float(trade["pnl"]) == pytest.approx(-20.0)


def test_perda_anormal_trava_o_ativo_e_grava_o_aviso(tmp_path):
    r, risk, _ = closed_by_broker(tmp_path, BrokerExecutor(Exit(30.0, -70.0, 0.5, True)))
    assert risk.halted and not risk.halt_daily and "perda anormal" in risk.halt_reason  # nao some na virada do dia
    assert "risco planejado de 20.00" in r.anomaly_file.read_text()


def test_perda_pequena_abaixo_do_piso_nao_trava(tmp_path):
    r, _, _ = build(tmp_path, ENTRY_ROWS, {}, StopExecutor())
    r.anomaly_file, r.stop_dist = tmp_path / ANOMALY_FILE, 0.1
    r._check_anomaly(-0.9, 1.0, r.now_fn())  # 9x o risco, mas menos de 1 na moeda da conta
    assert not r.anomaly_file.exists() and not r.risk.halted
    r._check_anomaly(-1.1, 1.0, r.now_fn())
    assert r.anomaly_file.exists() and r.risk.halted


def test_fechamento_nosso_a_preco_absurdo_tambem_dispara(tmp_path):
    r, feed, risk = build(tmp_path, ENTRY_ROWS, {4: 1}, StopExecutor())
    r.anomaly_file = tmp_path / ANOMALY_FILE
    assert r.step() == "entrada"
    feed.rows.append((20, 25, 15, 20))  # abre muito alem do stop: sai na abertura, 4x o risco
    assert r.step() == "stop"
    assert r.anomaly_file.exists() and risk.halted


def test_aviso_trava_a_entrada_dos_outros_ativos_mas_nao_as_saidas(tmp_path):
    flag = tmp_path / ANOMALY_FILE
    flag.write_text("x")
    r, feed, _ = build(tmp_path, ENTRY_ROWS, {4: 1}, StopExecutor())
    r.anomaly_file = flag
    assert r.step() == "bloqueada" and r.executor.position() is None
    flag.unlink()
    feed.rows.append((100, 101, 99, 100))
    r.signals = lambda bars, f=r.signals: f(bars).assign(signal=[0] * (len(bars) - 1) + [1])
    r.now_fn = lambda: feed.closed_bars(1)["datetime"].iloc[-1] + __import__("pandas").Timedelta(seconds=r.bar_s + 2)
    assert r.step() == "entrada"
    flag.write_text("x")
    feed.rows.append((100, 100, 70, 75))
    assert r.step() == "stop" and r.executor.position() is None


# ---- Kalshi -------------------------------------------------------------------------------------------------------
def fill(side, count, price, pnl=0.0, ticker="KXETHPERP1", source="user", at="2026-11-27T10:00:00.5Z"):
    return {"ticker": ticker, "side": side, "count": str(count), "price": str(price), "realized_pnl": str(pnl),
            "fees": "0.001", "order_source": source, "created_time": at}


class FillsHttp(FakeHttp):
    def __init__(self, pages):
        super().__init__()
        self.pages = pages

    def request(self, method, url, params=None, json=None, headers=None, timeout=None):
        if url.endswith("/margin/fills"):
            self.calls.append((method, "/margin/fills", params, json, headers))
            i = int((params or {}).get("cursor") or 0)
            return Resp({"fills": self.pages[i], "cursor": str(i + 1) if i + 1 < len(self.pages) else ""})
        return super().request(method, url, params, json, headers, timeout)


def kalshi_ex(pages):
    return KalshiPerpsExecutor("KXETHPERP1", "kid", None, env="demo", session=FillsHttp(pages), rebase=False)


def test_kalshi_soma_as_execucoes_de_saida_em_varias_paginas(monkeypatch):
    monkeypatch.setattr("quant.live.kalshi.sign", lambda *a: "x")
    pages = [[fill("ask", 6, 1.60, -0.6, source="system"), fill("ask", 9, 5.0, 9.9, ticker="KXBTCPERP1")],
             [fill("ask", 4, 1.70, -0.1, at="2026-11-27T09:59:00Z"), fill("bid", 10, 1.71, at="2026-11-27T08:00:00Z")]]
    ex = kalshi_ex(pages)
    out = ex.exit_result(1, 0.01, since=1_000_000.0)  # 10 contratos de 0,001
    assert out.gross == pytest.approx(-0.7) and out.fee == pytest.approx(0.002) and out.by_stop
    assert out.price == pytest.approx((6 * 1.60 + 4 * 1.70) / 10 / 0.001)
    assert ex.http.calls[-2][2]["min_ts"] == 999_400


def test_kalshi_saida_incompleta_nao_mistura_com_a_posicao_anterior(monkeypatch):
    monkeypatch.setattr("quant.live.kalshi.sign", lambda *a: "x")
    pages = [[fill("ask", 6, 1.6, -0.6), fill("bid", 10, 1.7, at="2026-11-27T09:00:00Z"),
              fill("ask", 8, 1.5, -1.0, at="2026-11-27T08:00:00Z")]]
    assert kalshi_ex(pages).exit_result(1, 0.01) is None


# ---- quem enxerga a trava -----------------------------------------------------------------------------------------
def test_destravar_apaga_o_aviso(tmp_path):
    (tmp_path / ANOMALY_FILE).write_text("x")

    class R:
        returncode, stdout, stderr = 0, "inactive", ""

    res = control.reset_risk(tmp_path / "live_state.json", tmp_path / "KILL", lambda cmd: R())
    assert res["ok"] and res["anomalia"] and not (tmp_path / ANOMALY_FILE).exists()


def test_painel_alerta_e_ia_enxergam_a_trava(tmp_path):
    (tmp_path / ANOMALY_FILE).write_text("2026-11-28 ETH perda anormal: -9.00\n")
    texto = observ.read_anomaly(tmp_path)
    assert "ETH" in texto
    snap = {"posicoes": [], "servicos": [], "kill": False, "anomalia": texto, "travados": [],
            "ia": {"ligada": False, "erros_24h": 0, "falhas_24h": 0}, "conta": {"disponivel": 1},
            "registro": {"diferenca": 0}}
    assert observ.problems(snap)[0]["nivel"] == "bad"
    foto = alerts.snapshot(run=lambda cmd: "active", state_path=tmp_path / "live_state.json",
                           selfcheck_path=tmp_path / "sc.json", kill_file=tmp_path / "KILL",
                           trades_path=tmp_path / "t.csv")
    eventos = alerts.diff_events(foto, {**foto, "anomalia": ""})
    assert len(eventos) == 1 and "PERDA ANORMAL" in eventos[0]
    assert alerts.diff_events(foto, foto) == []
    cfg = {**agent.DEFAULTS, "edge_min": 0}
    ctx = agent.Ctx(universe={"ETH"}, held={}, anomaly=True, now=1e9)
    acao = [{"acao": "abrir", "ativo": "ETH", "lado": "comprado", "usd": 10, "stop_pct": 1}]
    ok, bad = agent.validate(acao, ctx, cfg)
    assert not ok and "perda anormal" in bad[0]["why"]
    assert agent.validate(acao, ctx, {**cfg, "shadow": True})[0]  # sombra nao arrisca saldo
