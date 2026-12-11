"""Reconstrução do histórico do patrimônio a partir dos lançamentos já registrados."""
from datetime import date
from decimal import Decimal

from app.models import db, Movimentacao, ContaPagar, DespesaCartao, CartaoCredito, Divida, PatrimonioSnapshot
from app.services.patrimonio import reconstruir_historico

HOJE = date(2026, 12, 11)


def _valores(user_id):
    return {s.data: Decimal(str(s.valor)) for s in PatrimonioSnapshot.query.filter_by(user_id=user_id).all()}


def test_rebuilds_past_days_by_undoing_later_income_and_expenses(app):
    with app.app_context():
        db.session.add_all([
            Movimentacao(user_id=2, descricao="Salário", categoria="Salário", valor=Decimal("1000"), data_registro=date(2026, 12, 2)),
            ContaPagar(user_id=2, descricao="Mercado", categoria="Alimentação", valor=Decimal("300"), data_vencimento=date(2026, 12, 5), pago=True),
        ])
        cartao = CartaoCredito(user_id=2, nome="Cartão", limite=Decimal("500"))
        db.session.add(cartao)
        db.session.flush()
        db.session.add(DespesaCartao(user_id=2, descricao="Bar", valor=Decimal("50"), data_compra=date(2026, 12, 8),
                                     mes_fatura=12, ano_fatura=2026, cartao_id=cartao.id))
        db.session.commit()

        reconstruir_historico(2, HOJE, Decimal("650"))

        v = _valores(2)
        assert v[HOJE] == Decimal("650")
        assert v[date(2026, 12, 8)] == Decimal("650")   # nada aconteceu depois do dia 8
        assert v[date(2026, 12, 5)] == Decimal("700")   # antes da compra no cartão
        assert v[date(2026, 12, 2)] == Decimal("1000")  # antes do mercado
        assert date(2026, 12, 3) not in v               # só dias com lançamento viram ponto


def test_debt_installment_does_not_change_past_net_worth(app):
    with app.app_context():
        db.session.add_all([
            Divida(user_id=2, tipo="eu_devo", descricao="Acordo Banco", valor_total=Decimal("1000"),
                   valor_pago=Decimal("100"), total_parcelas=10, parcelas_pagas=1, valor_parcela=Decimal("100"),
                   data_vencimento=date(2027, 1, 10)),
            ContaPagar(user_id=2, descricao="Acordo BANCO (1/10)", categoria="Outros", valor=Decimal("100"),
                       data_vencimento=date(2026, 12, 10), pago=True),
            ContaPagar(user_id=2, descricao="Padaria", categoria="Alimentação", valor=Decimal("10"),
                       data_vencimento=date(2026, 12, 9), pago=True),
        ])
        db.session.commit()

        reconstruir_historico(2, HOJE, Decimal("-500"))

        # A parcela do dia 10 baixa o caixa e a dívida juntos: o dia 9 termina igual a hoje.
        assert _valores(2)[date(2026, 12, 9)] == Decimal("-500")


def test_existing_snapshots_are_never_overwritten(app):
    with app.app_context():
        db.session.add_all([
            PatrimonioSnapshot(user_id=2, data=date(2026, 12, 5), valor=Decimal("123")),
            ContaPagar(user_id=2, descricao="Luz", categoria="Moradia", valor=Decimal("50"),
                       data_vencimento=date(2026, 12, 5), pago=True),
        ])
        db.session.commit()

        reconstruir_historico(2, HOJE, Decimal("0"))

        assert _valores(2)[date(2026, 12, 5)] == Decimal("123")
