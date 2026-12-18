"""Varias estrategias num processo: cada ativo em uma so, cada estrategia com a sua regra."""
import csv
import re
from pathlib import Path

import pytest
from test_live_perdas import BrokerExecutor
from test_live_robustez import ENTRY_ROWS, build
from test_multi import FakeFeed, FakeKalshiEx

from quant.live import config, estrategias
from quant.live.models import Exit

BASE = {"QUANT_ASSETS": "BTC,ETH,SOL,NVDA", "QUANT_DONCHIAN": "55", "QUANT_TIMEFRAME": "1h",
        "QUANT_DIRECTION": "both", "QUANT_NOTIONAL": "20"}


def montar(**extra):
    return estrategias.montar({**BASE, **extra}.get)


class TestMontar:
    def test_sem_estrategias_extras_tudo_fica_na_padrao(self):
        (e,) = montar()
        assert e.nome == "trend_1h" and e.ativos == ("BTC", "ETH", "SOL", "NVDA")
        assert e.env("QUANT_DONCHIAN") == "55"

    def test_estrategia_extra_pega_seus_ativos_e_troca_so_o_que_define(self):
        padrao, longo = montar(QUANT_STRATEGIES="longo", QUANT_LONGO_ASSETS="nvda",
                               QUANT_LONGO_DIRECTION="long", QUANT_LONGO_TIMEFRAME="15m")
        assert padrao.ativos == ("BTC", "ETH", "SOL") and longo.ativos == ("NVDA",)
        assert longo.env("QUANT_DIRECTION") == "long" and longo.env("QUANT_TIMEFRAME") == "15m"
        assert longo.env("QUANT_DONCHIAN") == "55" and longo.env("QUANT_ER", "0.5") == "0.5"  # o resto vem do global
        assert padrao.env("QUANT_DIRECTION") == "both"  # a padrao nao enxerga as trocas da outra

    def test_rotulo_da_padrao_vem_de_quant_strategy(self):
        nomes = [e.nome for e in montar(QUANT_STRATEGY="cripto", QUANT_STRATEGIES="acoes", QUANT_ACOES_ASSETS="NVDA")]
        assert nomes == ["cripto", "acoes"]

    def test_todos_os_ativos_nas_extras_dispensa_a_padrao(self):
        (e,) = montar(QUANT_STRATEGIES="tudo_aqui", QUANT_TUDO_AQUI_ASSETS="BTC,ETH,SOL,NVDA")
        assert e.nome == "tudo_aqui"

    @pytest.mark.parametrize(("extra", "erro"), [
        ({"QUANT_STRATEGIES": "a,b", "QUANT_A_ASSETS": "BTC", "QUANT_B_ASSETS": "BTC,ETH"}, "duas estrategias"),
        ({"QUANT_STRATEGIES": "a", "QUANT_A_ASSETS": "XRP"}, "QUANT_ASSETS"),
        ({"QUANT_STRATEGIES": "a"}, "defina QUANT_A_ASSETS"),
        ({"QUANT_STRATEGIES": "1x", "QUANT_1X_ASSETS": "BTC"}, "invalido"),
        ({"QUANT_STRATEGIES": "trend_1h", "QUANT_TREND_1H_ASSETS": "BTC"}, "repetida"),
        ({"QUANT_STRATEGIES": "a,a", "QUANT_A_ASSETS": "BTC"}, "repetida"),
        ({"QUANT_STRATEGIES": "flow", "QUANT_FLOW_ASSETS": "BTC"}, "reservado"),
        ({"QUANT_STRATEGIES": "a", "QUANT_A_ASSETS": "BTC", "QUANT_A_DIRECTION": "short"}, "QUANT_A_DIRECTION"),
        ({"QUANT_STRATEGIES": "a", "QUANT_A_ASSETS": "BTC", "QUANT_A_TIMEFRAME": "4h"}, "QUANT_A_TIMEFRAME"),
        ({"QUANT_STRATEGIES": "a", "QUANT_A_ASSETS": "BTC", "QUANT_A_NOTIONAL": "0"}, "QUANT_A_NOTIONAL"),
        ({"QUANT_STRATEGIES": "a", "QUANT_A_ASSETS": "FOO"}, "desconhecido"),
    ])
    def test_configuracao_que_nao_fecha_e_recusada(self, extra, erro):
        with pytest.raises(ValueError, match=erro):
            montar(**extra)

    def test_nenhuma_variavel_global_colide_com_nome_mais_chave(self):
        """Se alguem criar QUANT_<ALGO>_<CHAVE> global, o nome <algo> tem de entrar em COLIDEM."""
        src = Path(estrategias.__file__).parents[1]
        fontes = [p for p in src.rglob("*.py") if p.name != "estrategias.py"]  # o exemplo da doc nao conta
        nomes = {m for p in fontes for m in re.findall(r"QUANT_[A-Z0-9_]+", p.read_text(encoding="utf-8"))}
        chaves = (*estrategias.CHAVES, "ASSETS")
        colidem = {n for n in nomes for k in chaves if n.endswith("_" + k) and n != f"QUANT_{k}"}
        assert colidem <= estrategias.COLIDEM


class TestBuildMultiComEstrategias:
    ENV = {"QUANT_MODE": "testnet", "QUANT_VENUE": "kalshi", "QUANT_ASSETS": "BTC,ETH,NVDA", "QUANT_NOTIONAL": "20",
           "QUANT_TIMEFRAME": "1h", "QUANT_DONCHIAN": "55", "QUANT_STATE": "/x/y/live_state.json",
           "QUANT_TRADES_LOG": "/x/trades.csv", "QUANT_STRATEGIES": "acoes_long", "QUANT_ACOES_LONG_ASSETS": "NVDA",
           "QUANT_ACOES_LONG_DIRECTION": "long", "QUANT_ACOES_LONG_TIMEFRAME": "15m",
           "QUANT_ACOES_LONG_DONCHIAN": "30", "QUANT_ACOES_LONG_NOTIONAL": "10", "QUANT_ACOES_LONG_MAX_DAILY_LOSS": "2"}

    @pytest.fixture(autouse=True)
    def fakes(self, monkeypatch):
        monkeypatch.setattr(config, "build_kalshi", lambda mode, env, ticker=None: FakeKalshiEx(1.0))
        monkeypatch.setattr(config, "build_feed", lambda *a, **k: FakeFeed())
        monkeypatch.setattr(config, "KalshiFeed", lambda tk, tf, env="demo": FakeFeed())
        monkeypatch.setattr(config, "make_signals", lambda e: ("sinais", e("QUANT_DONCHIAN")))

    def test_cada_ativo_roda_com_a_regra_da_sua_estrategia(self):
        m = config.build_multi(self.ENV.get)
        btc, nvda = m.runners["BTC"], m.runners["NVDA"]
        assert (btc.strategy, btc.long_only, btc.bar_s, btc.notional) == ("trend_1h", False, 3600, 20.0)
        assert (nvda.strategy, nvda.long_only, nvda.bar_s, nvda.notional) == ("acoes_long", True, 900, 10.0)
        assert btc.signals == ("sinais", "55") and nvda.signals == ("sinais", "30")
        assert btc.risk.limits.max_daily_loss == 20.0 and nvda.risk.limits.max_daily_loss == 2.0
        assert nvda.label == "kalshi/testnet:NVDA"  # a origem continua terminando no ativo (relatorios dependem)
        assert nvda.state_path.name == "live_state.NVDA.json"  # o estado nao muda de nome: posicao aberta segue

    def test_sem_estrategias_extras_continua_como_antes(self):
        env = {k: v for k, v in self.ENV.items() if "STRATEGIES" not in k and "ACOES_LONG" not in k}
        m = config.build_multi(env.get)
        assert {r.strategy for r in m.runners.values()} == {"trend_1h"} and list(m.runners) == ["BTC", "ETH", "NVDA"]

    def test_configuracao_invalida_nao_sobe(self):
        with pytest.raises(SystemExit, match="duas estrategias"):
            config.build_multi({**self.ENV, "QUANT_STRATEGIES": "acoes_long,outra",
                                "QUANT_OUTRA_ASSETS": "NVDA"}.get)

    def test_um_ativo_so_recusa_estrategias(self, monkeypatch):
        monkeypatch.setenv("QUANT_STRATEGIES", "acoes_long")
        with pytest.raises(SystemExit, match="so vale com QUANT_ASSETS"):
            config.build_runner()


def test_trade_conta_para_a_estrategia_que_abriu(tmp_path):
    """O ativo mudou de estrategia com a posicao aberta: o resultado vai para quem abriu."""
    ex = BrokerExecutor(Exit(price=95.0, gross=-5.0, fee=0.1, by_stop=True))
    r, feed, _ = build(tmp_path, ENTRY_ROWS, {4: 1}, ex)
    r.trades_path, r.strategy = tmp_path / "trades.csv", "antiga"
    assert r.step() == "entrada"
    r.strategy = "nova"
    ex._pos = None
    feed.rows.append((100, 101, 99, 100))
    r.signals = lambda bars, f=r.signals: f(bars).assign(signal=0)
    r.step()
    with r.trades_path.open(newline="") as f:
        assert list(csv.DictReader(f))[-1]["estrategia"] == "antiga"
