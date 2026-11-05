from __future__ import annotations
from decimal import Decimal
from werkzeug.security import check_password_hash
from app.models import db, User, Categoria, OrcamentoMensal, ContaPagar

def test_admin_configuracoes(admin_client):
    res = admin_client.get("/configuracoes")
    assert res.status_code == 200

def test_admin_user_crud(admin_client, app):
    # Add user
    res = admin_client.post("/admin/user/add", data={
        "username": "novo_user",
        "senha": "password123",
        "is_admin": "nao"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        u = User.query.filter_by(username="novo_user").first()
        assert u is not None
        assert u.is_admin is False
        u_id = u.id

    # Edit user password
    res = admin_client.post(f"/admin/user/{u_id}/edit", data={"senha": "new_password456"}, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        u = db.session.get(User, u_id)
        assert check_password_hash(u.password_hash, "new_password456")

    # Delete user
    res = admin_client.post(f"/admin/user/{u_id}/delete", follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        assert db.session.get(User, u_id) is None

    # Self-deletion prevented
    res = admin_client.post("/admin/user/1/delete", follow_redirects=True)
    assert res.status_code == 200
    assert "Operação negada." in res.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(User, 1) is not None

def test_categoria_crud_and_cascade(admin_client, app):
    # Add category
    res = admin_client.post("/categoria/add", data={
        "nome": "Assinaturas",
        "tipo": "despesa",
        "macro_grupo": "lazer"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        cat = Categoria.query.filter_by(nome="Assinaturas").first()
        assert cat is not None
        assert cat.tipo == "despesa_lazer"
        cat_id = cat.id

        # Create a bill referencing this category
        from datetime import date
        c = ContaPagar(user_id=2, descricao="Streaming", categoria="Assinaturas", valor=Decimal("30.00"), data_vencimento=date(2026, 11, 10))
        db.session.add(c)
        db.session.commit()
        c_id = c.id

    # Edit category and verify cascade rename
    res = admin_client.post(f"/categoria/{cat_id}/edit", data={
        "nome": "Streaming e Lazer",
        "macro_grupo": "lazer"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        cat = db.session.get(Categoria, cat_id)
        assert cat.nome == "Streaming e Lazer"
        bill = db.session.get(ContaPagar, c_id)
        assert bill.categoria == "Streaming e Lazer"

    # Delete category
    res = admin_client.post(f"/categoria/{cat_id}/delete", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        assert db.session.get(Categoria, cat_id) is None

def test_orcamento_crud_and_auto(auth_client, app):
    # Add manual orcamento
    res = auth_client.post("/orcamento/add", data={
        "categoria": "Alimentação",
        "limite": "1200.00"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        orc = OrcamentoMensal.query.filter_by(user_id=2, categoria="Alimentação").first()
        assert orc is not None
        assert orc.limite == Decimal("1200.00")
        orc_id = orc.id

    # Delete orcamento
    res = auth_client.post(f"/orcamento/{orc_id}/delete", follow_redirects=False)
    assert res.status_code == 302
    with app.app_context():
        assert db.session.get(OrcamentoMensal, orc_id) is None

    # Auto orcamento with 50/30/20
    res = auth_client.post("/orcamento/auto", data={
        "renda_base_hidden": "10000.00",
        "perfil_orcamento_hidden": "padrao"
    }, follow_redirects=False)
    assert res.status_code == 302

    with app.app_context():
        orcs = OrcamentoMensal.query.filter_by(user_id=2).all()
        assert len(orcs) > 0

