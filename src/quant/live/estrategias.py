"""Varias estrategias num processo so, cada uma com a sua regra (direcao, tempo grafico, canal, stop, valor...).

``QUANT_ASSETS`` continua sendo a lista de TODOS os ativos do robo (o painel, o fluxo e os relatorios leem dela).
``QUANT_STRATEGIES=nome1,nome2`` declara estrategias extras. Cada uma pega para si os ativos de ``QUANT_<NOME>_ASSETS``
(todos precisam estar tambem em ``QUANT_ASSETS``) e pode trocar qualquer chave de ``CHAVES``, por exemplo
``QUANT_LONGO_DIRECTION=long``. A chave que faltar vem do valor global. Os ativos que sobram ficam na estrategia padrao
(rotulo ``QUANT_STRATEGY``, regra global). Sem ``QUANT_STRATEGIES`` nada muda.

Um ativo so pode estar em UMA estrategia: na Kalshi cada mercado tem uma posicao liquida so por conta, entao duas regras
no mesmo ativo se atropelariam (uma fecharia ou dobraria a posicao da outra). O estado continua em
``live_state.<ATIVO>.json``: mudar um ativo de estrategia nao perde a posicao aberta.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from .. import control
from . import assets as assets_mod

# o que cada estrategia pode trocar (sem o prefixo QUANT_); validado com as mesmas faixas do painel
CHAVES = ("DIRECTION", "TIMEFRAME", "DONCHIAN", "ER", "STOP_ATR", "TRAIL_ATR", "VOL_SIZE", "NOTIONAL",
          "MAX_DAILY_LOSS", "FLOW_MIN")
# variaveis globais que um nome de estrategia + chave reproduziria (ex.: estrategia "flow" + ASSETS)
COLIDEM = frozenset({"QUANT_FLOW_ASSETS"})
NOME = re.compile(r"[a-z][a-z0-9_]{0,23}")

Env = Callable[..., "str | None"]


@dataclass(frozen=True)
class Estrategia:
    nome: str
    ativos: tuple[str, ...]
    env: Env  # o ambiente visto por esta estrategia: as trocas dela por cima do global


def _sobre(env: Env, trocas: dict[str, str]) -> Env:
    def get(key: str, default: str | None = None) -> str | None:
        return trocas[key] if key in trocas else env(key, default)
    return get


def _trocas(env: Env, pre: str) -> dict[str, str]:
    out = {}
    for k in CHAVES:
        v = (env(pre + k, "") or "").strip()
        if v:
            try:
                out[f"QUANT_{k}"] = control.SETTINGS[f"QUANT_{k}"](v)
            except control.SettingError as e:
                raise ValueError(f"{pre}{k}: {e}") from None
    return out


def montar(env: Env) -> list[Estrategia]:
    """Divide ``QUANT_ASSETS`` entre as estrategias. ValueError com a explicacao se a configuracao nao fecha."""
    todos = assets_mod.parse(env("QUANT_ASSETS", "") or "")
    padrao = env("QUANT_STRATEGY", "trend_1h") or "trend_1h"
    dono: dict[str, str] = {}
    extras: list[Estrategia] = []
    for nome in [x.strip().lower() for x in (env("QUANT_STRATEGIES", "") or "").split(",") if x.strip()]:
        if not NOME.fullmatch(nome):
            raise ValueError(f"nome de estrategia invalido: {nome!r} (letras minusculas, numeros e _, ate 24)")
        if nome == padrao or any(e.nome == nome for e in extras):
            raise ValueError(f"estrategia repetida: {nome!r} (o rotulo da padrao e {padrao!r})")
        pre = f"QUANT_{nome.upper()}_"
        if any(pre + k in COLIDEM for k in (*CHAVES, "ASSETS")):
            raise ValueError(f"nome de estrategia reservado: {nome!r}")
        ativos = assets_mod.parse(env(pre + "ASSETS", "") or "")
        if not ativos:
            raise ValueError(f"estrategia {nome}: defina {pre}ASSETS")
        fora = [a for a in ativos if a not in todos]
        if fora:
            raise ValueError(f"estrategia {nome}: {', '.join(fora)} precisa estar tambem em QUANT_ASSETS")
        for a in ativos:
            if a in dono:
                raise ValueError(f"{a} esta em duas estrategias ({dono[a]} e {nome}); na Kalshi cada mercado tem uma "
                                 "posicao so, entao cada ativo vai em uma estrategia")
            dono[a] = nome
        extras.append(Estrategia(nome, tuple(ativos), _sobre(env, _trocas(env, pre))))
    resto = tuple(a for a in todos if a not in dono)
    return ([Estrategia(padrao, resto, env)] if resto else []) + extras


def descrever(e: Estrategia) -> str:
    """Uma linha para o log de partida: quem opera o que e com qual regra."""
    g = e.env
    return (f"estrategia {e.nome}: {len(e.ativos)} ativo(s) {','.join(e.ativos)} | {g('QUANT_TIMEFRAME', '5m')} "
            f"direcao={g('QUANT_DIRECTION', 'both')} canal={g('QUANT_DONCHIAN', '20')} er={g('QUANT_ER', '0.5')} "
            f"stop={g('QUANT_STOP_ATR', '2.0')}xATR trail={g('QUANT_TRAIL_ATR', '0')} vol={g('QUANT_VOL_SIZE', '0')} "
            f"valor={g('QUANT_NOTIONAL', '25')} perda_dia={g('QUANT_MAX_DAILY_LOSS', '20')}")
