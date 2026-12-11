from __future__ import annotations
import pytest
from werkzeug.security import check_password_hash

from app.blueprints import auth as auth_module
from app.models import db, User
from app.services.login_throttle import LoginThrottle


class FakeClock:
    def __init__(self, inicio: float = 1_000_000.0):
        self.agora = inicio

    def __call__(self) -> float:
        return self.agora

    def avancar(self, segundos: float) -> None:
        self.agora += segundos


@pytest.fixture(autouse=True)
def relogio(monkeypatch) -> FakeClock:
    """Cada teste recebe um limitador próprio e um relógio controlado."""
    clock = FakeClock()
    monkeypatch.setattr(auth_module, "login_throttle", LoginThrottle(relogio=clock))
    return clock


def _errar_login(client, username: str = "felipe", senha: str = "errada") -> None:
    client.post("/login", data={"username": username, "senha": senha}, follow_redirects=True)


def _sessao_logada(client) -> bool:
    with client.session_transaction() as sess:
        return "user_id" in sess


def test_sexta_tentativa_com_senha_correta_e_recusada_apos_cinco_erros(client, app):
    for _ in range(5):
        _errar_login(client)

    res = client.post("/login", data={"username": "felipe", "senha": "user123"}, follow_redirects=True)

    assert "Muitas tentativas" in res.get_data(as_text=True)
    assert _sessao_logada(client) is False


def test_bloqueio_nao_revela_se_o_usuario_existe(client, app):
    for _ in range(5):
        _errar_login(client, username="ninguem_com_esse_nome")

    res = client.post("/login", data={"username": "ninguem_com_esse_nome", "senha": "x"}, follow_redirects=True)

    assert "Muitas tentativas" in res.get_data(as_text=True)


def test_bloqueio_nao_afeta_outro_usuario(client, app):
    for _ in range(5):
        _errar_login(client, username="felipe")

    res = client.post("/login", data={"username": "admin", "senha": "admin123"}, follow_redirects=False)

    assert res.status_code == 302
    assert _sessao_logada(client) is True


def test_login_correto_antes_do_quinto_erro_zera_o_contador(client, app):
    for _ in range(4):
        _errar_login(client)
    client.post("/login", data={"username": "felipe", "senha": "user123"}, follow_redirects=False)
    client.get("/logout")

    for _ in range(4):
        _errar_login(client)
    res = client.post("/login", data={"username": "felipe", "senha": "user123"}, follow_redirects=False)

    assert res.status_code == 302
    assert _sessao_logada(client) is True


def test_bloqueio_expira_depois_de_quinze_minutos(client, app, relogio):
    for _ in range(5):
        _errar_login(client)

    relogio.avancar(15 * 60 + 1)
    res = client.post("/login", data={"username": "felipe", "senha": "user123"}, follow_redirects=False)

    assert res.status_code == 302
    assert _sessao_logada(client) is True


def test_bloqueio_continua_dentro_da_janela(client, app, relogio):
    for _ in range(5):
        _errar_login(client)

    relogio.avancar(14 * 60)
    res = client.post("/login", data={"username": "felipe", "senha": "user123"}, follow_redirects=True)

    assert "Muitas tentativas" in res.get_data(as_text=True)
    assert _sessao_logada(client) is False


# --- Senha com no mínimo 8 caracteres ------------------------------------

def test_perfil_recusa_senha_curta_sem_alterar_nada(auth_client, app):
    res = auth_client.post("/perfil", data={"username": "felipe_novo", "senha": "curta7"}, follow_redirects=True)

    assert "8 caracteres" in res.get_data(as_text=True)
    with app.app_context():
        user = db.session.get(User, 2)
        assert user.username == "felipe"
        assert check_password_hash(user.password_hash, "user123")


def test_admin_nao_cria_usuario_com_senha_curta(admin_client, app):
    admin_client.post("/admin/user/add", data={"username": "novato", "senha": "1234567"}, follow_redirects=False)

    with app.app_context():
        assert User.query.filter_by(username="novato").first() is None


def test_admin_aceita_senha_com_oito_caracteres_na_criacao(admin_client, app):
    admin_client.post("/admin/user/add", data={"username": "novato", "senha": "12345678"}, follow_redirects=False)

    with app.app_context():
        assert User.query.filter_by(username="novato").first() is not None


def test_admin_nao_troca_senha_para_uma_curta(admin_client, app):
    admin_client.post("/admin/user/2/edit", data={"senha": "abc"}, follow_redirects=False)

    with app.app_context():
        user = db.session.get(User, 2)
        assert check_password_hash(user.password_hash, "user123")
