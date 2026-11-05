from __future__ import annotations
import pytest
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash
from app import create_app
from app.models import db, User, Categoria

@pytest.fixture
def app():
    test_config = {
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "WTF_CSRF_ENABLED": False,
        "SECRET_KEY": "test-secret-key"
    }
    app = create_app(test_config)
    
    with app.app_context():
        db.create_all()
        # Seed basic categories
        for nome, tipo in [
            ("Moradia", "despesa_essencial"),
            ("Alimentação", "despesa_essencial"),
            ("Transporte", "despesa_essencial"),
            ("Lazer", "despesa_lazer"),
            ("Salário", "receita"),
            ("Investimentos", "receita"),
            ("Outros", "despesa_essencial"),
        ]:
            db.session.add(Categoria(nome=nome, tipo=tipo))
            
        admin = User(
            username="admin",
            password_hash=generate_password_hash("admin123"),
            is_admin=True,
            created_at=datetime.now(timezone.utc)
        )
        user = User(
            username="felipe",
            password_hash=generate_password_hash("user123"),
            is_admin=False,
            created_at=datetime.now(timezone.utc)
        )
        db.session.add_all([admin, user])
        db.session.commit()
        
        yield app
        db.session.remove()
        db.drop_all()

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def auth_client(client, app):
    with client.session_transaction() as sess:
        sess["user_id"] = 2
        sess["username"] = "felipe"
        sess["is_admin"] = False
    return client

@pytest.fixture
def admin_client(client, app):
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["username"] = "admin"
        sess["is_admin"] = True
    return client
