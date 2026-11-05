from decimal import Decimal
from datetime import date
from app.models import Movimentacao, ContaPagar, Investimento, CartaoCredito, DespesaCartao
from app.services.financial_service import (
    calc_resumo_financeiro, calc_cartoes_info, calc_alertas
)

def test_calc_resumo_financeiro():
    movs = [
        Movimentacao(valor=Decimal("5000.00")),
        Movimentacao(valor=Decimal("1200.00")),
    ]
    contas = [
        ContaPagar(valor=Decimal("1500.00"), pago=True),
        ContaPagar(valor=Decimal("500.00"), pago=False),
    ]
    despesas_cartao = [
        DespesaCartao(valor=Decimal("800.00"), pago=True),
        DespesaCartao(valor=Decimal("400.00"), pago=False),
    ]
    inv_mes = [
        Investimento(valor_aporte=Decimal("1000.00")),
    ]
    carteira = [
        Investimento(valor_atual=Decimal("25000.00"), resgatado=False),
    ]

    resumo = calc_resumo_financeiro(movs, contas, despesas_cartao, inv_mes, carteira)

    assert resumo["total_receitas"] == Decimal("6200.00")
    assert resumo["total_contas_pagas"] == Decimal("2300.00")
    assert resumo["total_contas_pendentes"] == Decimal("900.00")
    assert resumo["total_investido_mes"] == Decimal("1000.00")
    # Saldo = 6200 - 2300 - 1000 = 2900
    assert resumo["saldo_consolidado"] == Decimal("2900.00")
    assert resumo["patrimonio_total"] == Decimal("25000.00")

def test_calc_cartoes_info():
    cartoes = [
        CartaoCredito(id=1, nome="Nubank", limite=Decimal("5000.00")),
        CartaoCredito(id=2, nome="Inter", limite=Decimal("2000.00")),
    ]
    despesas = [
        DespesaCartao(cartao_id=1, valor=Decimal("1000.00"), pago=False),
        DespesaCartao(cartao_id=1, valor=Decimal("500.00"), pago=False),
        DespesaCartao(cartao_id=2, valor=Decimal("1000.00"), pago=False),
    ]

    info = calc_cartoes_info(cartoes, despesas)
    assert len(info) == 2
    assert info[0]["uso"] == Decimal("1500.00")
    assert info[0]["disponivel"] == Decimal("3500.00")
    assert info[0]["pct"] == 30.0

    assert info[1]["uso"] == Decimal("1000.00")
    assert info[1]["pct"] == 50.0

def test_calc_alertas():
    hoje = date(2026, 11, 5)
    contas = [
        ContaPagar(data_vencimento=date(2026, 11, 2), pago=False),
        ContaPagar(data_vencimento=date(2026, 11, 5), pago=False),
        ContaPagar(data_vencimento=date(2026, 11, 10), pago=False),
        ContaPagar(data_vencimento=date(2026, 11, 1), pago=True),
    ]
    alertas = calc_alertas(contas, hoje)
    assert len(alertas) == 2
    assert "1 conta(s) em atraso" in alertas[0]
    assert "1 conta(s) com vencimento hoje" in alertas[1]
