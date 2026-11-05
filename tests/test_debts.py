from __future__ import annotations
from decimal import Decimal
from datetime import date
from app.models import db, Divida

def test_add_and_liquidar_acordo_divida(auth_client, app):
    res = auth_client.post("/divida/add", data={
        "tipo": "eu_devo",
        "descricao": "Empréstimo Santander",
        "credor": "Santander",
        "valor_total": "8000.00",
        "valor_pago": "0.00",
        "total_parcelas": "12",
        "parcelas_pagas": "0",
        "valor_parcela": "666.67",
        "data_vencimento": "2026-11-25",
        "valor_acordo": "2400.00",
        "condicoes_acordo": "À vista PIX 70% desc",
        "validade_acordo": "2026-11-30"
    }, follow_redirects=False)
    assert res.status_code == 302
    assert "tab-dividas" in res.headers["Location"]

    with app.app_context():
        div = Divida.query.filter_by(user_id=2).first()
        assert div is not None
        assert div.valor_total == Decimal("8000.00")
        assert div.valor_acordo == Decimal("2400.00")
        assert div.tem_acordo is True
        assert div.desconto_acordo_pct == 70
        assert div.economia_acordo == Decimal("5600.00")
        div_id = div.id

    # Liquidar acordo
    res = auth_client.post(f"/divida/{div_id}/liquidar_acordo", follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        div = db.session.get(Divida, div_id)
        assert div.quitada is True
        assert div.valor_pago == Decimal("2400.00")
        assert div.economia_gerada == Decimal("5600.00")
        assert div.parcelas_pagas == 12

def test_amortizar_and_edit_divida(auth_client, app):
    with app.app_context():
        d = Divida(
            user_id=2,
            tipo="eu_devo",
            descricao="Financiamento",
            valor_total=Decimal("1000.00"),
            valor_pago=Decimal("0.00"),
            total_parcelas=10,
            parcelas_pagas=0,
            valor_parcela=Decimal("100.00"),
            quitada=False
        )
        db.session.add(d)
        db.session.commit()
        div_id = d.id

    # Amortizar parcela
    res = auth_client.post(f"/divida/{div_id}/pagar", data={"valor_abater": "100.00"}, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        d = db.session.get(Divida, div_id)
        assert d.valor_pago == Decimal("100.00")
        assert d.parcelas_pagas == 1
        assert d.quitada is False

    # Marcar quitada diretamente
    res = auth_client.post(f"/divida/{div_id}/pagar", data={"marcar_quitada": "sim"}, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        d = db.session.get(Divida, div_id)
        assert d.quitada is True
        assert d.valor_pago == Decimal("1000.00")

    # Delete
    res = auth_client.post(f"/divida/{div_id}/delete", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        assert db.session.get(Divida, div_id) is None

