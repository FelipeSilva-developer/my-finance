from __future__ import annotations
from datetime import datetime, timezone
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from werkzeug.security import check_password_hash, generate_password_hash
from app.models import db, User
from app.services.login_throttle import login_throttle

auth_bp = Blueprint("auth", __name__)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        if not session.get("is_admin"):
            return redirect(url_for("dashboard.dashboard"))
        return f(*args, **kwargs)
    return decorated_function

def normal_user_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login"))
        if session.get("is_admin"):
            return redirect(url_for("admin.configuracoes"))
        return f(*args, **kwargs)
    return decorated_function

@auth_bp.route("/sw.js")
def sw():
    return current_app.send_static_file("sw.js")

SENHA_MINIMA = 8
MSG_SENHA_CURTA = "A senha deve ter pelo menos 8 caracteres."
MSG_LOGIN_BLOQUEADO = "Muitas tentativas de login. Aguarde alguns minutos e tente novamente."


def senha_valida(senha: str) -> bool:
    return len(senha) >= SENHA_MINIMA


def _iniciar_sessao(user: User) -> None:
    user.last_login = datetime.now(timezone.utc)
    db.session.commit()
    session.permanent = True
    session["user_id"] = user.id
    session["username"] = user.username
    session["is_admin"] = user.is_admin


def _destino_pos_login(user: User):
    if user.is_admin:
        return redirect(url_for("admin.configuracoes"))
    return redirect(url_for("dashboard.dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        senha = request.form.get("senha") or ""
        if login_throttle.bloqueado(username):
            flash(MSG_LOGIN_BLOQUEADO, "error")
            return render_template("login.html")
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, senha):
            login_throttle.limpar(username)
            _iniciar_sessao(user)
            return _destino_pos_login(user)
        login_throttle.registrar_falha(username)
        flash("Usuário ou senha incorretos.", "error")
    return render_template("login.html")

@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))

@auth_bp.route("/perfil", methods=["GET", "POST"])
@normal_user_required
def perfil():
    user = db.session.get(User, session["user_id"])
    if not user:
        session.clear()
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        novo_nome = (request.form.get("username") or "").strip()
        nova_senha = request.form.get("senha")
        if nova_senha and not senha_valida(nova_senha):
            flash(MSG_SENHA_CURTA, "error")
        elif novo_nome != user.username and User.query.filter_by(username=novo_nome).first():
            flash("Este nome de usuário já está em uso.", "error")
        else:
            user.username = novo_nome
            if nova_senha:
                user.password_hash = generate_password_hash(nova_senha)
            db.session.commit()
            session["username"] = user.username
            flash("Perfil atualizado com sucesso!", "success")
        return redirect(url_for("auth.perfil"))
    return render_template("perfil.html", user=user)
