from __future__ import annotations
import io
import sqlite3
import tempfile
import os
from datetime import date
from decimal import Decimal
from app.models import db, User, ContaBancaria, Movimentacao
from app import create_app

LEGACY_SECRET = "my-finance-secret-key-prod-2026"


def test_app_never_uses_the_hardcoded_legacy_secret(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "WTF_CSRF_ENABLED": False})
    assert app.config["SECRET_KEY"] != LEGACY_SECRET
    assert len(app.config["SECRET_KEY"]) >= 32


def test_secret_key_is_stable_across_restarts_without_environment_variable(monkeypatch, tmp_path):
    from app import chave_persistente
    monkeypatch.delenv("SECRET_KEY", raising=False)
    primeira = chave_persistente(tmp_path)
    segunda = chave_persistente(tmp_path)
    assert primeira == segunda
    assert len(primeira) >= 32


def test_app_uses_secret_key_from_environment(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "a-deployment-secret-with-enough-entropy-123")
    app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "WTF_CSRF_ENABLED": False})
    assert app.config["SECRET_KEY"] == "a-deployment-secret-with-enough-entropy-123"


def _sqlite_file_with_admin_takeover() -> bytes:
    """Banco SQLite válido com as tabelas exigidas e um usuário admin forjado."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE user (id INTEGER PRIMARY KEY, username TEXT, password_hash TEXT, is_admin BOOLEAN);
        CREATE TABLE movimentacao (id INTEGER PRIMARY KEY);
        CREATE TABLE conta_pagar (id INTEGER PRIMARY KEY);
        INSERT INTO user (id, username, password_hash, is_admin) VALUES (99, 'hacker', 'x', 1);
        """
    )
    conn.commit()
    conn.close()
    with open(path, "rb") as f:
        data = f.read()
    os.remove(path)
    return data


# --- Backup: somente administradores -------------------------------------

def test_regular_user_cannot_download_database(auth_client):
    res = auth_client.get("/backup/download")
    assert res.status_code == 302
    assert b"SQLite format 3" not in res.data


def test_admin_can_download_database(admin_client):
    res = admin_client.get("/backup/download")
    assert res.status_code == 200
    assert res.data.startswith(b"SQLite format 3")


def test_regular_user_cannot_restore_database(auth_client, app):
    data = {"backup_file": (io.BytesIO(_sqlite_file_with_admin_takeover()), "evil.db")}
    res = auth_client.post("/backup/restore", data=data, content_type="multipart/form-data")
    assert res.status_code == 302
    with app.app_context():
        assert User.query.filter_by(username="hacker").first() is None


# --- IDOR: conta bancária de outro usuário ------------------------------

def _conta_do_admin(app) -> int:
    with app.app_context():
        conta = ContaBancaria(user_id=1, nome="Conta do admin", saldo_inicial=Decimal("500.00"))
        db.session.add(conta)
        db.session.commit()
        return conta.id


def test_cannot_post_receita_into_another_users_account(auth_client, app):
    conta_alheia = _conta_do_admin(app)
    res = auth_client.post("/receita/add", data={
        "descricao": "Pix recebido",
        "categoria": "Salário",
        "valor": "100,00",
        "conta_bancaria_id": str(conta_alheia),
    })
    assert res.status_code == 404
    with app.app_context():
        assert Movimentacao.query.filter_by(user_id=2).count() == 0
        conta = db.session.get(ContaBancaria, conta_alheia)
        assert conta.saldo_atual == Decimal("500.00")


def test_cannot_edit_receita_to_another_users_account(auth_client, app):
    conta_alheia = _conta_do_admin(app)
    with app.app_context():
        mov = Movimentacao(user_id=2, descricao="Salário", categoria="Salário",
                           valor=Decimal("1000.00"), data_registro=date(2026, 5, 1))
        db.session.add(mov)
        db.session.commit()
        mov_id = mov.id
    res = auth_client.post(f"/receita/{mov_id}/edit", data={
        "descricao": "Salário",
        "categoria": "Salário",
        "valor": "1000,00",
        "conta_bancaria_id": str(conta_alheia),
    })
    assert res.status_code == 404
    with app.app_context():
        assert db.session.get(Movimentacao, mov_id).conta_bancaria_id is None
