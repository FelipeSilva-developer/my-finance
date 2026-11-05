from __future__ import annotations
from decimal import Decimal
from datetime import date
from app.models import db, Investimento, MetaPatrimonial, Movimentacao

def test_meta_patrimonial_crud(auth_client, app):
    res = auth_client.post("/meta/add", data={
        "objetivo": "Reserva de Emergência",
        "valor_alvo": "30000.00",
        "prazo_meses": "12"
    }, follow_redirects=False)
    assert res.status_code == 302
    assert "tab-patrimonio" in res.headers["Location"]

    with app.app_context():
        meta = MetaPatrimonial.query.filter_by(user_id=2).first()
        assert meta is not None
        assert meta.valor_alvo == Decimal("30000.00")
        meta_id = meta.id

    # Edit meta
    res = auth_client.post(f"/meta/{meta_id}/edit", data={
        "objetivo": "Reserva Ampliada",
        "valor_alvo": "35000.00",
        "prazo_meses": "18"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        meta = db.session.get(MetaPatrimonial, meta_id)
        assert meta.objetivo == "Reserva Ampliada"
        assert meta.valor_alvo == Decimal("35000.00")
        assert meta.prazo_meses == 18

    # Delete meta
    res = auth_client.post(f"/meta/{meta_id}/delete", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        assert db.session.get(MetaPatrimonial, meta_id) is None

def test_investimento_lifecycle(auth_client, app):
    # Create meta first
    with app.app_context():
        meta = MetaPatrimonial(user_id=2, objetivo="Carro", valor_alvo=Decimal("50000.00"), prazo_meses=24)
        db.session.add(meta)
        db.session.commit()
        meta_id = meta.id

    # Add investimento
    res = auth_client.post("/investimento/add", data={
        "ativo": "cdb inter",
        "tipo": "Renda Fixa",
        "taxa_rendimento": "100% CDI",
        "valor_aporte": "5000.00",
        "data_aporte": "2026-11-01",
        "meta_id": str(meta_id)
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        inv = Investimento.query.filter_by(user_id=2, ativo="CDB INTER").first()
        assert inv is not None
        assert inv.valor_aporte == Decimal("5000.00")
        assert inv.valor_atual == Decimal("5000.00")
        assert inv.resgatado is False
        assert inv.meta_id == meta_id
        inv_id = inv.id

    # Update valor_atual
    res = auth_client.post(f"/investimento/{inv_id}/update", data={
        "valor_atual": "5150.00"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        inv = db.session.get(Investimento, inv_id)
        assert inv.valor_atual == Decimal("5150.00")

    # Resgatar investimento
    res = auth_client.post(f"/investimento/{inv_id}/resgatar", follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        inv = db.session.get(Investimento, inv_id)
        assert inv.resgatado is True
        assert inv.meta_id is None
        # Check generated Movimentacao
        mov = Movimentacao.query.filter_by(user_id=2, categoria="Investimentos").first()
        assert mov is not None
        assert mov.valor == Decimal("5150.00")
        assert "Resgate: CDB INTER" in mov.descricao

    # Delete investimento
    res = auth_client.post(f"/investimento/{inv_id}/delete", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        assert db.session.get(Investimento, inv_id) is None

