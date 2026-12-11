from __future__ import annotations
from datetime import date, timedelta
from decimal import Decimal
from app.models import ZERO, to_decimal


def alertas_vencimento_proximo(contas, hoje: date, dias: int = 3) -> list[str]:
    limite = hoje + timedelta(days=dias)
    proximas = [c for c in contas if not c.pago and hoje < c.data_vencimento <= limite]
    if not proximas:
        return []
    return [f"Vencimento próximo: {len(proximas)} conta(s) vencem nos próximos {dias} dias."]


def alertas_orcamento(progresso: list[dict]) -> list[str]:
    textos = []
    for item in progresso:
        pct = item["pct"]
        if pct >= 100:
            textos.append(f"Orçamento de {item['categoria']} estourado ({pct:.0f}% do limite).")
        elif pct >= 80:
            textos.append(f"Atenção: {item['categoria']} já consumiu {pct:.0f}% do orçamento.")
    return textos


def alertas_saldo_negativo(contas_bancarias) -> list[str]:
    negativas = [c.nome for c in contas_bancarias if to_decimal(c.saldo_atual) < ZERO]
    if not negativas:
        return []
    return [f"Saldo negativo em: {', '.join(negativas)}."]
