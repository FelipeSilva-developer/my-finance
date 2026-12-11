from __future__ import annotations
from datetime import date
from decimal import Decimal
from app.models import db, Divida


def _divida_com_acordo(app) -> int:
    with app.app_context():
        d = Divida(
            user_id=2,
            descricao="Cartão atrasado",
            credor="Banco X",
            valor_total=Decimal("1000.00"),
            valor_pago=Decimal("0.00"),
            total_parcelas=1,
            parcelas_pagas=0,
            valor_parcela=Decimal("1000.00"),
            valor_acordo=Decimal("600.00"),
            condicoes_acordo="Pix à vista",
            validade_acordo=date(2026, 12, 31),
            link_acordo="https://exemplo.com/acordo",
        )
        db.session.add(d)
        db.session.commit()
        return d.id


def test_editing_debt_without_agreement_fields_keeps_the_agreement(auth_client, app):
    divida_id = _divida_com_acordo(app)

    # Formulário de edição não envia os campos de acordo.
    res = auth_client.post(f"/divida/{divida_id}/edit", data={
        "descricao": "Cartão atrasado (renegociado no app)",
        "credor": "Banco X",
        "valor_total": "1000,00",
        "valor_pago": "0,00",
        "total_parcelas": "1",
        "parcelas_pagas": "0",
        "valor_parcela": "1000,00",
    })
    assert res.status_code == 302

    with app.app_context():
        d = db.session.get(Divida, divida_id)
        assert d.descricao == "Cartão atrasado (renegociado no app)"
        assert d.valor_acordo == Decimal("600.00")
        assert d.condicoes_acordo == "Pix à vista"
        assert d.validade_acordo == date(2026, 12, 31)
        assert d.link_acordo == "https://exemplo.com/acordo"


def test_submitting_empty_agreement_field_clears_it(auth_client, app):
    divida_id = _divida_com_acordo(app)

    res = auth_client.post(f"/divida/{divida_id}/edit", data={
        "descricao": "Cartão atrasado",
        "credor": "Banco X",
        "valor_total": "1000,00",
        "valor_pago": "0,00",
        "total_parcelas": "1",
        "parcelas_pagas": "0",
        "valor_parcela": "1000,00",
        "valor_acordo": "",
        "condicoes_acordo": "",
        "validade_acordo": "",
        "link_acordo": "",
    })
    assert res.status_code == 302

    with app.app_context():
        d = db.session.get(Divida, divida_id)
        assert d.valor_acordo is None
        assert d.link_acordo is None
