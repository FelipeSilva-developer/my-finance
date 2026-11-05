from __future__ import annotations
from decimal import Decimal
from datetime import date
from app.models import db, Movimentacao

def test_add_receita(auth_client, app):
    res = auth_client.post("/receita/add", data={
        "descricao": "Salário Mensal",
        "categoria": "Salário",
        "valor": "8500,00",
        "data": "2026-11-05"
    }, follow_redirects=False)
    assert res.status_code == 302
    assert "tab-receitas" in res.headers["Location"]
    with app.app_context():
        mov = Movimentacao.query.filter_by(user_id=2).first()
        assert mov is not None
        assert mov.descricao == "Salário Mensal"
        assert mov.valor == Decimal("8500.00")
        assert mov.data_registro == date(2026, 11, 5)

def test_edit_receita(auth_client, app):
    with app.app_context():
        mov = Movimentacao(user_id=2, descricao="Old Desc", categoria="Outros", valor=Decimal("100.00"), data_registro=date(2026, 11, 1))
        db.session.add(mov)
        db.session.commit()
        mov_id = mov.id

    res = auth_client.post(f"/receita/{mov_id}/edit", data={
        "descricao": "New Desc",
        "categoria": "Salário",
        "valor": "250,50",
        "data": "2026-11-10"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        updated = db.session.get(Movimentacao, mov_id)
        assert updated.descricao == "New Desc"
        assert updated.valor == Decimal("250.50")
        assert updated.data_registro == date(2026, 11, 10)

def test_delete_receita(auth_client, app):
    with app.app_context():
        mov = Movimentacao(user_id=2, descricao="To Delete", categoria="Outros", valor=Decimal("50.00"), data_registro=date(2026, 11, 1))
        db.session.add(mov)
        db.session.commit()
        mov_id = mov.id

    res = auth_client.post(f"/receita/{mov_id}/delete", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        assert db.session.get(Movimentacao, mov_id) is None

