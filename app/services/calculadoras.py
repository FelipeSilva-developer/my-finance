from __future__ import annotations
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def _q(valor: Decimal) -> Decimal:
    return valor.quantize(CENT, rounding=ROUND_HALF_UP)


def juros_compostos(principal: Decimal, taxa_mensal_pct: Decimal, meses: int) -> dict:
    """Montante de um capital aplicado a juros compostos mensais (taxa em %)."""
    fator = (Decimal("1") + taxa_mensal_pct / Decimal("100")) ** meses
    montante = _q(principal * fator)
    return {"montante": montante, "juros": _q(montante - principal)}


def decimo_terceiro(salario_bruto: Decimal, meses_trabalhados: int) -> Decimal:
    """13º salário proporcional, sem descontos de INSS/IR (valor bruto estimado)."""
    meses = max(0, min(12, meses_trabalhados))
    return _q(salario_bruto * Decimal(meses) / Decimal(12))


def parcela_price(valor: Decimal, taxa_mensal_pct: Decimal, n: int) -> dict:
    """Parcela fixa pelo sistema Price (financiamentos e empréstimos)."""
    if n <= 0:
        raise ValueError("número de parcelas deve ser maior que zero")
    if taxa_mensal_pct == 0:
        parcela = _q(valor / Decimal(n))
    else:
        i = taxa_mensal_pct / Decimal("100")
        parcela = _q(valor * i / (Decimal("1") - (Decimal("1") + i) ** -n))
    total = _q(parcela * n)
    return {"parcela": parcela, "total": total, "juros_total": _q(total - valor)}
