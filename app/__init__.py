from __future__ import annotations
import os
import secrets
from pathlib import Path
from datetime import timedelta, date, datetime
from decimal import Decimal, ROUND_HALF_UP
import pytz
from flask import Flask, redirect, url_for, session
from flask_wtf.csrf import CSRFProtect
from app.models import db, ZERO

csrf = CSRFProtect()


def chave_persistente(raiz: Path) -> str:
    """Lê (ou cria, uma única vez) a chave de sessão em instance/secret_key.

    Assim o login continua válido depois de reiniciar o servidor, e a chave nunca
    fica escrita no código-fonte.
    """
    arquivo = raiz / "instance" / "secret_key"
    if arquivo.exists():
        chave = arquivo.read_text(encoding="utf-8").strip()
        if len(chave) >= 32:
            return chave
    chave = secrets.token_hex(32)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(chave, encoding="utf-8")
    return chave

def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=60)
    # Chave de sessão: variável de ambiente, ou um arquivo local criado uma única vez.
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or chave_persistente(Path(__file__).resolve().parent.parent)
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    
    base_dir = Path(__file__).resolve().parent.parent
    db_path = base_dir / "financeiro.db"
    
    database_url = os.environ.get("DATABASE_URL")
    if database_url:
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    else:
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path.as_posix()}"
        
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    
    if test_config:
        app.config.update(test_config)
        
    # Limite global de upload (comprovantes e extratos têm limite próprio, menor).
    app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024

    csrf.init_app(app)
    db.init_app(app)

    @app.context_processor
    def inject_app_version():
        return {"app_version": APP_VERSION}

    # Template filters
    @app.template_filter("brl")
    def brl_filter(value) -> str:
        try:
            dec_val = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        except Exception:
            dec_val = ZERO
        prefix = "- R$ " if dec_val < 0 else "R$ "
        return prefix + f"{abs(dec_val):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    @app.template_filter("money_input")
    def money_input_filter(value) -> str:
        try:
            dec_val = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        except Exception:
            dec_val = ZERO
        return f"{dec_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    @app.template_filter("datetime_br")
    def datetime_br_filter(dt) -> str:
        if not dt:
            return "-"
        try:
            br_tz = pytz.timezone('America/Sao_Paulo')
            if hasattr(dt, 'tzinfo') and dt.tzinfo is not None:
                dt = dt.astimezone(br_tz)
            else:
                utc_tz = pytz.timezone('UTC')
                dt = utc_tz.localize(dt).astimezone(br_tz)
            return dt.strftime("%d/%m/%Y às %H:%M")
        except Exception:
            return str(dt)

    # Blueprints registration
    from app.blueprints.auth import auth_bp
    from app.blueprints.dashboard import dashboard_bp
    from app.blueprints.transactions import transactions_bp
    from app.blueprints.bills import bills_bp
    from app.blueprints.cards import cards_bp
    from app.blueprints.investments import investments_bp
    from app.blueprints.debts import debts_bp
    from app.blueprints.admin import admin_bp
    from app.blueprints.accounts import accounts_bp
    from app.blueprints.projection import projection_bp
    from app.blueprints.backup import backup_bp
    from app.blueprints.features import features_bp
    from app.version import APP_VERSION

    app.register_blueprint(features_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(transactions_bp)
    app.register_blueprint(bills_bp)
    app.register_blueprint(cards_bp)
    app.register_blueprint(investments_bp)
    app.register_blueprint(debts_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(accounts_bp)
    app.register_blueprint(projection_bp)
    app.register_blueprint(backup_bp)

    def url_build_error_handler(error, endpoint, values):
        for rule in app.url_map.iter_rules():
            if rule.endpoint.endswith('.' + endpoint):
                return url_for(rule.endpoint, **values)
        raise error

    app.url_build_error_handlers.append(url_build_error_handler)

    with app.app_context():
        db.create_all()

    return app
