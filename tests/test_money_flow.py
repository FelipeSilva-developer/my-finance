from __future__ import annotations
from datetime import date
from decimal import Decimal
from app.models import db, ContaBancaria, CartaoCredito, DespesaCartao, Investimento, Movimentacao
from app.services.financial_service import calc_projecao_fluxo_caixa


def _conta(app, user_id=2, saldo="0.00", nome="Conta") -> int:
    with app.app_context():
        c = ContaBancaria(user_id=user_id, nome=nome, saldo_inicial=Decimal(saldo))
        db.session.add(c)
        db.session.commit()
        return c.id


# --- Fatura paga debita a conta de pagamento -----------------------------

def test_paid_card_invoice_debits_its_payment_account(app):
    conta_id = _conta(app, saldo="1000.00")
    with app.app_context():
        cartao = CartaoCredito(user_id=2, nome="Nu", limite=Decimal("5000"), dia_fechamento=5,
                               dia_vencimento=12, conta_pagamento_id=conta_id)
        db.session.add(cartao)
        db.session.commit()
        db.session.add(DespesaCartao(user_id=2, cartao_id=cartao.id, descricao="Mercado",
                                     valor=Decimal("300.00"), data_compra=date(2026, 5, 2),
                                     mes_fatura=5, ano_fatura=2026, pago=True))
        db.session.commit()
        assert db.session.get(ContaBancaria, conta_id).saldo_atual == Decimal("700.00")


def test_unpaid_card_invoice_does_not_touch_the_account(app):
    conta_id = _conta(app, saldo="1000.00")
    with app.app_context():
        cartao = CartaoCredito(user_id=2, nome="Nu", limite=Decimal("5000"), dia_fechamento=5,
                               dia_vencimento=12, conta_pagamento_id=conta_id)
        db.session.add(cartao)
        db.session.commit()
        db.session.add(DespesaCartao(user_id=2, cartao_id=cartao.id, descricao="Mercado",
                                     valor=Decimal("300.00"), data_compra=date(2026, 5, 2),
                                     mes_fatura=5, ano_fatura=2026, pago=False))
        db.session.commit()
        assert db.session.get(ContaBancaria, conta_id).saldo_atual == Decimal("1000.00")


# --- Investimentos: aporte debita e resgate credita a conta --------------

def test_investment_contribution_debits_chosen_account(app):
    conta_id = _conta(app, saldo="2000.00")
    with app.app_context():
        db.session.add(Investimento(user_id=2, ativo="CDB", tipo="Renda Fixa",
                                    valor_aporte=Decimal("500.00"), valor_atual=Decimal("500.00"),
                                    data_aporte=date(2026, 5, 1), conta_bancaria_id=conta_id))
        db.session.commit()
        assert db.session.get(ContaBancaria, conta_id).saldo_atual == Decimal("1500.00")


def test_redeeming_an_investment_twice_credits_only_once(auth_client, app):
    conta_id = _conta(app, saldo="0.00")
    with app.app_context():
        inv = Investimento(user_id=2, ativo="CDB", tipo="Renda Fixa",
                           valor_aporte=Decimal("500.00"), valor_atual=Decimal("560.00"),
                           data_aporte=date(2026, 5, 1), conta_bancaria_id=conta_id)
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

    auth_client.post(f"/investimento/{inv_id}/resgatar")
    auth_client.post(f"/investimento/{inv_id}/resgatar")

    with app.app_context():
        resgates = Movimentacao.query.filter(Movimentacao.descricao.like("Resgate:%")).all()
        assert len(resgates) == 1
        assert resgates[0].conta_bancaria_id == conta_id
        # Aporte de 500 debitado + resgate de 560 creditado.
        assert db.session.get(ContaBancaria, conta_id).saldo_atual == Decimal("60.00")


# --- Projeção: receita do mês corrente não pode ser contada duas vezes ----

def test_current_month_income_is_not_counted_twice_in_projection(app):
    conta_id = _conta(app, saldo="0.00")
    hoje = date(2026, 5, 10)
    with app.app_context():
        db.session.add(Movimentacao(user_id=2, conta_bancaria_id=conta_id, descricao="Salário",
                                    categoria="Salário", valor=Decimal("3000.00"),
                                    data_registro=date(2026, 5, 5)))
        db.session.commit()
        proj = calc_projecao_fluxo_caixa(user_id=2, start_date=hoje, meses=1)
        # Saldo já reflete o salário lançado na conta; nada deve ser somado de novo.
        assert proj["saldo_inicial_total"] == Decimal("3000.00")
        assert proj["meses"][0]["receita_projetada"] == Decimal("0.00")
        assert proj["meses"][0]["saldo_final"] == Decimal("3000.00")
