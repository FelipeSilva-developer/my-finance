from __future__ import annotations
from decimal import Decimal

from app.models import db, CartaoCredito, ContaPagar, DespesaCartao


def test_conta_parcelada_soma_exatamente_o_valor_informado(auth_client, app):
    res = auth_client.post("/conta/add", data={
        "descricao": "Notebook",
        "categoria": "Outros",
        "valor": "100,00",
        "data_vencimento": "2026-03-10",
        "tipo_lancamento": "parcelado",
        "total_parcelas": "3",
        "parcela_inicial": "1",
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        parcelas = ContaPagar.query.filter_by(user_id=2).order_by(ContaPagar.parcela_atual).all()
        assert [p.valor for p in parcelas] == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]
        assert sum(p.valor for p in parcelas) == Decimal("100.00")


def test_despesa_de_cartao_parcelada_soma_exatamente_o_valor_informado(auth_client, app):
    with app.app_context():
        cartao = CartaoCredito(user_id=2, nome="Visa", limite=Decimal("5000.00"),
                               dia_fechamento=5, dia_vencimento=10)
        db.session.add(cartao)
        db.session.commit()
        cartao_id = cartao.id

    res = auth_client.post("/cartao/despesa/add", data={
        "cartao_id": str(cartao_id),
        "descricao": "Tenis",
        "valor": "100,00",
        "total_parcelas": "3",
        "categoria": "Outros",
        "data_compra": "2026-03-01",
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        parcelas = DespesaCartao.query.filter_by(user_id=2).order_by(DespesaCartao.parcela_atual).all()
        assert [p.valor for p in parcelas] == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]
        assert sum(p.valor for p in parcelas) == Decimal("100.00")
