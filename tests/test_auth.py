from __future__ import annotations
from werkzeug.security import check_password_hash
from app.models import db, User

def test_login_page_get(client):
    res = client.get("/login")
    assert res.status_code == 200
    assert b"login" in res.data.lower() or b"entrar" in res.data.lower() or b"usu" in res.data.lower()

def test_login_success_normal_user(client):
    res = client.post("/login", data={"username": "felipe", "senha": "user123"}, follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/")
    with client.session_transaction() as sess:
        assert sess["user_id"] == 2
        assert sess["username"] == "felipe"
        assert sess["is_admin"] is False

def test_login_success_admin_user(client):
    res = client.post("/login", data={"username": "admin", "senha": "admin123"}, follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/configuracoes")
    with client.session_transaction() as sess:
        assert sess["user_id"] == 1
        assert sess["is_admin"] is True

def test_login_invalid_password(client):
    res = client.post("/login", data={"username": "felipe", "senha": "wrong"}, follow_redirects=True)
    assert res.status_code == 200
    assert "Usuário ou senha incorretos." in res.get_data(as_text=True)

def test_logout(auth_client):
    res = auth_client.get("/logout", follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/login")
    with auth_client.session_transaction() as sess:
        assert "user_id" not in sess

def test_login_required_redirects(client):
    res = client.get("/", follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/login")

def test_admin_blocked_from_normal_user_route(admin_client):
    res = admin_client.get("/", follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/configuracoes")

def test_normal_user_blocked_from_admin_route(auth_client):
    res = auth_client.get("/configuracoes", follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/")

def test_perfil_update(auth_client, app):
    res = auth_client.post("/perfil", data={"username": "felipe_updated", "senha": "newpassword123"}, follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        user = db.session.get(User, 2)
        assert user.username == "felipe_updated"
        assert check_password_hash(user.password_hash, "newpassword123")

def test_perfil_duplicate_username(auth_client, app):
    res = auth_client.post("/perfil", data={"username": "admin", "senha": ""}, follow_redirects=True)
    assert res.status_code == 200
    assert "Este nome de usuário já está em uso." in res.get_data(as_text=True)
    with app.app_context():
        user = db.session.get(User, 2)
        assert user.username != "admin"

