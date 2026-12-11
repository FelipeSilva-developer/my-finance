"""Bens (imóvel, veículo): entram nos ativos do patrimônio líquido pelo valor atual."""
from decimal import Decimal

from app.models import Bem, db
from app.services.patrimonio import calc_patrimonio


def test_bens_somam_nos_ativos():
    p = calc_patrimonio(
        saldos_contas=[Decimal("100.00")],
        investimentos=Decimal("0"),
        a_receber=Decimal("0"),
        dividas_a_pagar=Decimal("40000.00"),
        faturas_pendentes=Decimal("0"),
        bens=Decimal("56598.00"),
    )
    assert p["bens"] == Decimal("56598.00")
    assert p["ativos"] == Decimal("56698.00")
    assert p["liquido"] == Decimal("16698.00")


def test_cadastrar_bem_entra_no_patrimonio_da_visao_geral(auth_client, app):
    res = auth_client.post("/bem/add", data={"descricao": "Jetta 2.0", "tipo": "Veículo", "valor_atual": "56.598,00"})
    assert res.status_code == 302
    with app.app_context():
        bem = Bem.query.filter_by(user_id=2).one()
        assert bem.valor_atual == Decimal("56598.00")
    html = auth_client.get("/?tab=tab-visao").get_data(as_text=True)
    assert "Bens" in html
    assert "56.598,00" in html


def test_editar_bem_atualiza_valor(auth_client, app):
    auth_client.post("/bem/add", data={"descricao": "Apartamento", "tipo": "Imóvel", "valor_atual": "350.000,00"})
    with app.app_context():
        bem_id = Bem.query.filter_by(user_id=2).one().id
    auth_client.post(f"/bem/{bem_id}/edit", data={"descricao": "Apartamento", "tipo": "Imóvel", "valor_atual": "360.000,00"})
    with app.app_context():
        assert db.session.get(Bem, bem_id).valor_atual == Decimal("360000.00")


def test_valor_invalido_e_recusado(auth_client):
    res = auth_client.post("/bem/add", data={"descricao": "Carro", "tipo": "Veículo", "valor_atual": "abc"})
    assert res.status_code == 400


def test_bem_de_outro_usuario_nao_pode_ser_alterado(auth_client, app):
    with app.app_context():
        alheio = Bem(user_id=1, descricao="Casa do admin", tipo="Imóvel", valor_atual=Decimal("1.00"))
        db.session.add(alheio)
        db.session.commit()
        alheio_id = alheio.id
    assert auth_client.post(f"/bem/{alheio_id}/edit", data={"descricao": "x", "tipo": "Imóvel", "valor_atual": "9,00"}).status_code == 404
    assert auth_client.post(f"/bem/{alheio_id}/delete").status_code == 404
