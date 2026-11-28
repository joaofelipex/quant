from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Fill:
    side: int  # +1 compra, -1 venda
    qty: float
    price: float
    fee: float = 0.0


@dataclass(frozen=True)
class Exit:
    """Como uma posicao fechada fora do runner saiu, segundo a corretora."""
    price: float  # preco medio de saida, na escala do feed
    gross: float  # resultado bruto, na moeda da conta
    fee: float  # taxas da saida
    by_stop: bool  # executada pela propria corretora (stop ou liquidacao)


@dataclass(frozen=True)
class Position:
    side: int  # +1 long, -1 short
    qty: float
    entry: float
