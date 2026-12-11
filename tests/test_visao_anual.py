"""Visão anual: quebra mês a mês coerente com o resumo do ano, e orçamento comparado com o limite anual."""
from datetime import date
from decimal import Decimal

from app.models import ContaPagar, Investimento, Movimentacao, OrcamentoMensal, db
from app.services.financial_service import calc_resumo_mensal


def _lancar(app):
    with app.app_context():
        db.session.add_all([
            Movimentacao(user_id=2, descricao="Salário", categoria="Salário", valor=Decimal("3000.00"), data_registro=date(2026, 3, 5)),
            Movimentacao(user_id=2, descricao="Salário", categoria="Salário", valor=Decimal("3000.00"), data_registro=date(2026, 4, 5)),
            ContaPagar(user_id=2, descricao="Mercado", categoria="Alimentação", valor=Decimal("500.00"), data_vencimento=date(2026, 3, 10), pago=True),
            ContaPagar(user_id=2, descricao="Mercado", categoria="Alimentação", valor=Decimal("700.00"), data_vencimento=date(2026, 4, 10), pago=True),
            ContaPagar(user_id=2, descricao="Luz", categoria="Moradia", valor=Decimal("200.00"), data_vencimento=date(2026, 4, 20), pago=False),
            Investimento(user_id=2, ativo="CDB", tipo="Renda Fixa", valor_aporte=Decimal("100.00"), valor_atual=Decimal("100.00"), data_aporte=date(2026, 4, 6)),
        ])
        db.session.commit()


def test_resumo_mensal_soma_igual_ao_resumo_do_ano(app):
    _lancar(app)
    with app.app_context():
        meses = calc_resumo_mensal(
            Movimentacao.query.all(), ContaPagar.query.all(), [], Investimento.query.all()
        )
    assert len(meses) == 12
    abril = meses[3]
    assert abril["receitas"] == Decimal("3000.00")
    assert abril["contas_pagas"] == Decimal("700.00")
    assert abril["aportes"] == Decimal("100.00")
    assert abril["saldo"] == Decimal("2200.00")
    assert meses[2]["saldo"] == Decimal("2500.00")
    assert sum(m["saldo"] for m in meses) == Decimal("4700.00")


def test_visao_anual_mostra_tabela_mes_a_mes(auth_client, app):
    _lancar(app)
    html = auth_client.get("/?view=anual&year=2026&tab=tab-visao").get_data(as_text=True)
    assert "Mês a mês" in html
    assert "2.200,00" in html  # saldo de abril


def test_visao_mensal_nao_mostra_tabela_mes_a_mes(auth_client, app):
    _lancar(app)
    html = auth_client.get("/?view=mensal&month=4&year=2026&tab=tab-visao").get_data(as_text=True)
    assert "Mês a mês" not in html


def test_orcamento_na_visao_anual_usa_limite_de_12_meses(auth_client, app):
    _lancar(app)
    with app.app_context():
        db.session.add(OrcamentoMensal(user_id=2, categoria="Alimentação", limite=Decimal("600.00")))
        db.session.commit()
    mensal = auth_client.get("/?view=mensal&month=4&year=2026&tab=tab-visao").get_data(as_text=True)
    assert "Orçamento de Alimentação estourado" in mensal  # 700 de 600 no mês
    anual = auth_client.get("/?view=anual&year=2026&tab=tab-visao").get_data(as_text=True)
    assert "Orçamento de Alimentação estourado" not in anual  # 1.200 de 7.200 no ano
