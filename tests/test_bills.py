from __future__ import annotations
from decimal import Decimal
from datetime import date
from app.models import db, ContaPagar

def test_add_conta_single(auth_client, app):
    res = auth_client.post("/conta/add", data={
        "descricao": "Aluguel",
        "categoria": "Moradia",
        "valor": "2400.00",
        "data_vencimento": "2026-11-05",
        "tipo_lancamento": "unico"
    }, follow_redirects=False)
    assert res.status_code == 302
    assert "tab-cronograma" in res.headers["Location"]
    with app.app_context():
        c = ContaPagar.query.filter_by(user_id=2).first()
        assert c is not None
        assert c.descricao == "Aluguel"
        assert c.valor == Decimal("2400.00")
        assert c.pago is False

def test_add_conta_parcelado(auth_client, app):
    res = auth_client.post("/conta/add", data={
        "descricao": "Curso",
        "categoria": "Educação",
        "valor": "1200.00",
        "data_vencimento": "2026-11-10",
        "tipo_lancamento": "parcelado",
        "total_parcelas": "3",
        "parcela_inicial": "1"
    }, follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        contas = ContaPagar.query.filter_by(user_id=2).order_by(ContaPagar.parcela_atual.asc()).all()
        assert len(contas) == 3
        assert contas[0].valor == Decimal("400.00")
        assert contas[0].parcela_atual == 1
        assert contas[0].total_parcelas == 3
        assert contas[0].grupo_recorrencia_id is not None
        assert contas[1].data_vencimento == date(2026, 12, 10)
        assert contas[2].data_vencimento == date(2027, 1, 10)

def test_add_conta_assinatura(auth_client, app):
    res = auth_client.post("/conta/add", data={
        "descricao": "Netflix",
        "categoria": "Lazer",
        "valor": "55.90",
        "data_vencimento": "2026-11-15",
        "tipo_lancamento": "assinatura"
    }, follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        contas = ContaPagar.query.filter_by(user_id=2, categoria="Lazer").all()
        assert len(contas) == 60
        assert contas[0].total_parcelas == 999

def test_toggle_conta(auth_client, app):
    with app.app_context():
        c = ContaPagar(user_id=2, descricao="Luz", categoria="Moradia", valor=Decimal("150.00"), data_vencimento=date(2026, 11, 20), pago=False)
        db.session.add(c)
        db.session.commit()
        cid = c.id

    res = auth_client.post(f"/conta/{cid}/toggle", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        c = db.session.get(ContaPagar, cid)
        assert c.pago is True

    # Toggle back
    auth_client.post(f"/conta/{cid}/toggle", follow_redirects=False)
    with app.app_context():
        c = db.session.get(ContaPagar, cid)
        assert c.pago is False

def test_edit_conta(auth_client, app):
    with app.app_context():
        c = ContaPagar(user_id=2, descricao="Internet", categoria="Moradia", valor=Decimal("100.00"), data_vencimento=date(2026, 11, 15), pago=False)
        db.session.add(c)
        db.session.commit()
        cid = c.id

    res = auth_client.post(f"/conta/{cid}/edit", data={
        "descricao": "Internet Fibra",
        "categoria": "Moradia",
        "valor": "130.00",
        "data_vencimento": "2026-11-18"
    }, follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        c = db.session.get(ContaPagar, cid)
        assert c.descricao == "Internet Fibra"
        assert c.valor == Decimal("130.00")
        assert c.data_vencimento == date(2026, 11, 18)

def test_delete_conta_single_and_recorrencia(auth_client, app):
    with app.app_context():
        grp = "grp_test"
        c1 = ContaPagar(user_id=2, descricao="Parc 1", categoria="Outros", valor=Decimal("50.00"), data_vencimento=date(2026, 11, 1), pago=False, grupo_recorrencia_id=grp)
        c2 = ContaPagar(user_id=2, descricao="Parc 2", categoria="Outros", valor=Decimal("50.00"), data_vencimento=date(2026, 12, 1), pago=False, grupo_recorrencia_id=grp)
        db.session.add_all([c1, c2])
        db.session.commit()
        c1_id = c1.id

    # Delete all in group
    res = auth_client.post(f"/conta/{c1_id}/delete", data={"deletar_tudo": "sim"}, follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        remaining = ContaPagar.query.filter_by(grupo_recorrencia_id=grp).all()
        assert len(remaining) == 0

