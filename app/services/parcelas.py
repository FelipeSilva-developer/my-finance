from __future__ import annotations
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

CENTAVO = Decimal("0.01")


def dividir_em_parcelas(total: Decimal, n: int) -> list[Decimal]:
    """Divide `total` em `n` parcelas em centavos que somam exatamente o total.

    As primeiras n-1 parcelas recebem o valor truncado em centavos; a última
    absorve a diferença de centavos.
    """
    if n < 1:
        raise ValueError("O número de parcelas deve ser maior que zero.")
    total = Decimal(total).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    base = (total / n).quantize(CENTAVO, rounding=ROUND_DOWN)
    ultima = total - base * (n - 1)
    return [base] * (n - 1) + [ultima]
