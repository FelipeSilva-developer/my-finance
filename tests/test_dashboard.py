from __future__ import annotations
from decimal import Decimal
from datetime import date
from app.models import db, Movimentacao, ContaPagar, CartaoCredito, DespesaCartao

def test_dashboard_view_monthly(auth_client, app):
    with app.app_context():
        # Setup data for user 2 (felipe)
        mov = Movimentacao(user_id=2, descricao="Salário", categoria="Salário", valor=Decimal("5000.00"), data_registro=date(2026, 11, 5))
        conta = ContaPagar(user_id=2, descricao="Aluguel", categoria="Moradia", valor=Decimal("1500.00"), data_vencimento=date(2026, 11, 10), pago=True)
        card = CartaoCredito(user_id=2, nome="Nubank", limite=Decimal("10000.00"), dia_fechamento=5, dia_vencimento=12)
        db.session.add_all([mov, conta, card])
        db.session.commit()

        desp = DespesaCartao(user_id=2, cartao_id=card.id, descricao="Mercado", valor=Decimal("300.00"), data_compra=date(2026, 11, 2), mes_fatura=11, ano_fatura=2026, categoria="Alimentação", pago=False)
        db.session.add(desp)
        db.session.commit()

    res = auth_client.get("/?view=mensal&month=11&year=2026&tab=tab-visao")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "Aluguel" in html
    assert "Painel de Controle" in html

    res_rec = auth_client.get("/?view=mensal&month=11&year=2026&tab=tab-receitas")
    assert res_rec.status_code == 200
    assert "Salário" in res_rec.get_data(as_text=True)

def test_dashboard_view_anual(auth_client, app):
    res = auth_client.get("/?view=anual&year=2026")
    assert res.status_code == 200

def test_ajuda_page(auth_client):
    res = auth_client.get("/ajuda")
    assert res.status_code == 200

def test_relatorio_pdf(auth_client, app):
    # Monthly
    res = auth_client.get("/relatorio_pdf/11/2026")
    assert res.status_code == 200
    assert "11/2026" in res.get_data(as_text=True)

    # Yearly (mes = 0)
    res_ano = auth_client.get("/relatorio_pdf/0/2026")
    assert res_ano.status_code == 200
    assert "Ano Completo" in res_ano.get_data(as_text=True)
