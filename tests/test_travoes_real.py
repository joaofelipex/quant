"""Travoes do modo real: perda acumulada, teto por ordem, limites com confirmacao e preco fora do candle."""
import pandas as pd
import pytest
from test_kalshi import FakeHttp

from quant.live import config, kalshi
from quant.live.executor import WideSpread
from quant.live.kalshi import KalshiPerpsExecutor, KalshiPriceOffFeed
from quant.live.risk import RiskLimits, RiskManager

D1, D2, D3 = (pd.Timestamp(f"2026-12-0{d} 12:00") for d in (1, 2, 3))


def risco(**kw):
    return RiskManager(RiskLimits(max_qty=1e9, max_daily_loss=100.0, **kw))


# ---- perda acumulada ------------------------------------------------------------------------------------------------
def test_perda_acumulada_trava_e_nao_some_na_virada_do_dia():
    r = risco(max_cum_loss=10.0)
    r.record_trade(-6.0, D1)
    assert not r.halted
    r.record_trade(-5.0, D2)  # dia novo: a perda do dia zera, a acumulada nao
    assert r.halted and "acumulada" in r.halt_reason and not r.halt_daily
    ok, why = r.check_entry(0.1, D3, D3)  # outro dia: continua travado (so uma pessoa destrava)
    assert not ok and "acumulada" in why


def test_perda_acumulada_sobrevive_ao_reinicio():
    r = risco(max_cum_loss=10.0)
    r.record_trade(-7.0, D1)
    novo = risco(max_cum_loss=10.0)
    novo.load(r.state())
    novo.record_trade(-4.0, D2)
    assert novo.halted


def test_ganho_compensa_a_acumulada_e_sem_limite_nao_trava():
    r = risco(max_cum_loss=10.0)
    for pnl in (-8.0, 5.0, -6.0):
        r.record_trade(pnl, D1)
    assert not r.halted  # -9 acumulado
    livre = risco()
    livre.record_trade(-50.0, D1)
    assert not livre.halted


# ---- teto por ordem -------------------------------------------------------------------------------------------------
def test_teto_por_ordem_recusa_entrada_grande():
    r = risco(max_order_usd=40.0)
    assert r.check_entry(1.0, D1, D1, usd=39.0)[0]
    ok, why = r.check_entry(1.0, D1, D1, usd=41.0)
    assert not ok and "teto por ordem" in why
    assert risco().check_entry(1.0, D1, D1, usd=1e9)[0]  # sem teto configurado, nada muda


# ---- limites obrigatorios do modo real ------------------------------------------------------------------------------
def env_de(d):
    return d.get


def test_modo_real_exige_cada_limite_sem_valor_padrao():
    with pytest.raises(SystemExit, match="QUANT_MAX_CUM_LOSS"):
        config.live_limits(env_de({"QUANT_NOTIONAL": "20", "QUANT_MAX_DAILY_LOSS": "5"}), "kalshi")


def test_modo_real_recusa_limite_invalido_ou_sem_confirmacao():
    base = {"QUANT_NOTIONAL": "20", "QUANT_MAX_DAILY_LOSS": "5", "QUANT_MAX_CUM_LOSS": "50"}
    with pytest.raises(SystemExit, match="QUANT_LIVE_CONFIRM=kalshi:20:5:50"):
        config.live_limits(env_de(base), "kalshi")
    with pytest.raises(SystemExit, match="QUANT_LIVE_CONFIRM"):  # mudou um limite e esqueceu de reconfirmar
        velha = {**base, "QUANT_MAX_CUM_LOSS": "500", "QUANT_LIVE_CONFIRM": "kalshi:20:5:50"}
        config.live_limits(env_de(velha), "kalshi")
    with pytest.raises(SystemExit, match="maiores que zero"):
        config.live_limits(env_de({**base, "QUANT_MAX_DAILY_LOSS": "0"}), "kalshi")
    with pytest.raises(SystemExit, match="nao e numero"):
        config.live_limits(env_de({**base, "QUANT_NOTIONAL": "vinte"}), "kalshi")


def test_modo_real_com_tudo_confirmado_devolve_os_limites():
    env = {"QUANT_NOTIONAL": "20", "QUANT_MAX_DAILY_LOSS": "5", "QUANT_MAX_CUM_LOSS": "50",
           "QUANT_LIVE_CONFIRM": "kalshi:20:5:50"}
    assert config.live_limits(env_de(env), "kalshi") == {"notional": 20.0, "daily": 5.0, "cum": 50.0}


def test_build_runner_live_sem_a_trava_de_mainnet_nem_chega_nos_limites(monkeypatch):
    monkeypatch.setenv("QUANT_MODE", "live")
    monkeypatch.setenv("QUANT_VENUE", "kalshi")
    monkeypatch.delenv("QUANT_ALLOW_MAINNET", raising=False)
    with pytest.raises(SystemExit, match="QUANT_ALLOW_MAINNET"):
        config.build_runner()


# ---- preco fora do candle (producao) --------------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def no_signing(monkeypatch):
    monkeypatch.setattr(kalshi, "sign", lambda *a: "assinatura")
    monkeypatch.setattr(kalshi.time, "sleep", lambda s: None)


def prod():
    return KalshiPerpsExecutor("KXETHPERP1", "kid", None, env="prod", session=FakeHttp())  # prod: sem rebase


def test_entrada_com_preco_longe_do_candle_nao_envia_ordem():
    ex = prod()
    with pytest.raises(KalshiPriceOffFeed) as e:
        ex.market_order(1, 0.01, 1900.0)  # mercado em 1716 (1,7160 / 0,001), candle em 1900: ~9,7% de distancia
    assert isinstance(e.value, WideSpread)  # o runner trata como livro ruim: pula a barra, sem travar
    assert not [c for c in ex.http.calls if c[1] == "/margin/orders"]


def test_entrada_perto_do_candle_passa_e_saida_nunca_e_bloqueada():
    ex = prod()
    assert ex.market_order(1, 0.01, 1717.0).qty == pytest.approx(0.01)
    ex.market_order(-1, 0.01, 5000.0, reduce_only=True)  # saida com hint absurdo: nao e checada
