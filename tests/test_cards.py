from __future__ import annotations
from decimal import Decimal
from datetime import date
from app.models import db, CartaoCredito, DespesaCartao

def test_cartao_crud(auth_client, app):
    # Add card
    res = auth_client.post("/cartao/add", data={
        "nome": "Nubank",
        "limite": "15000.00",
        "dia_fechamento": "5",
        "dia_vencimento": "12"
    }, follow_redirects=False)
    assert res.status_code == 302
    assert "meus_cartoes" in res.headers["Location"]

    with app.app_context():
        card = CartaoCredito.query.filter_by(user_id=2, nome="Nubank").first()
        assert card is not None
        assert card.limite == Decimal("15000.00")
        assert card.dia_fechamento == 5
        card_id = card.id

    # Edit card
    res = auth_client.post(f"/cartao/{card_id}/edit", data={
        "nome": "Nubank Ultravioleta",
        "limite": "20000.00",
        "dia_fechamento": "6",
        "dia_vencimento": "13"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        card = db.session.get(CartaoCredito, card_id)
        assert card.nome == "Nubank Ultravioleta"
        assert card.limite == Decimal("20000.00")

    # Delete card
    res = auth_client.post(f"/cartao/{card_id}/delete", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        assert db.session.get(CartaoCredito, card_id) is None

def test_despesa_cartao_parcelada_and_fatura(auth_client, app):
    with app.app_context():
        card = CartaoCredito(user_id=2, nome="Inter", limite=Decimal("5000.00"), dia_fechamento=10, dia_vencimento=17)
        db.session.add(card)
        db.session.commit()
        card_id = card.id

    # Add expense before closing day (day 5 < closing 10 -> fatura month is purchase month 11)
    res = auth_client.post("/cartao/despesa/add", data={
        "cartao_id": str(card_id),
        "descricao": "Monitor Dell",
        "valor": "900.00",
        "data_compra": "2026-11-05",
        "categoria": "Outros",
        "total_parcelas": "3"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        despesas = DespesaCartao.query.filter_by(user_id=2, cartao_id=card_id).order_by(DespesaCartao.parcela_atual.asc()).all()
        assert len(despesas) == 3
        # First installment: month 11, 2026
        assert despesas[0].mes_fatura == 11
        assert despesas[0].ano_fatura == 2026
        assert despesas[0].valor == Decimal("300.00")
        assert despesas[0].parcela_atual == 1
        # Second installment: month 12, 2026
        assert despesas[1].mes_fatura == 12
        assert despesas[1].ano_fatura == 2026
        # Third installment: month 1, 2027
        assert despesas[2].mes_fatura == 1
        assert despesas[2].ano_fatura == 2027

    # Test toggling whole invoice
    res = auth_client.post(f"/fatura/{card_id}/11/2026/toggle", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        d_nov = DespesaCartao.query.filter_by(user_id=2, cartao_id=card_id, mes_fatura=11).first()
        assert d_nov.pago is True

    # Test individual toggle
    res = auth_client.post(f"/cartao/despesa/{d_nov.id}/toggle", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        d_nov = db.session.get(DespesaCartao, d_nov.id)
        assert d_nov.pago is False

    # Test edit despesa
    res = auth_client.post(f"/cartao/despesa/{d_nov.id}/edit", data={
        "descricao": "Monitor Dell 4K",
        "valor": "350.00",
        "categoria": "Outros"
    }, follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        d_nov = db.session.get(DespesaCartao, d_nov.id)
        assert d_nov.descricao == "Monitor Dell 4K"
        assert d_nov.valor == Decimal("350.00")

    # Test delete all in group
    res = auth_client.post(f"/cartao/despesa/{d_nov.id}/delete", data={"deletar_tudo": "sim"}, follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        remaining = DespesaCartao.query.filter_by(user_id=2, cartao_id=card_id).all()
        assert len(remaining) == 0

