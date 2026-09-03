from __future__ import annotations
from datetime import datetime, date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import os
import sys
import uuid
import webbrowser
from threading import Timer
from pathlib import Path
import pytz
import calendar

from flask import Flask, flash, redirect, render_template, request, url_for, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import extract
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect

BASE_DIR_PATH = Path(__file__).resolve().parent
ZERO = Decimal("0.00")

def get_today_br():
    return datetime.now(pytz.timezone('America/Sao_Paulo')).date()

if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
    DATABASE_PATH = BASE_DIR / "financeiro.db"
    template_dir = os.path.join(sys._MEIPASS, 'templates')
    static_dir = os.path.join(sys._MEIPASS, 'static')
    env_path = os.path.join(sys._MEIPASS, '.env')
    if os.path.exists(env_path): load_dotenv(env_path)
else:
    BASE_DIR = BASE_DIR_PATH
    DATABASE_PATH = BASE_DIR / "financeiro.db"
    template_dir = os.path.join(BASE_DIR, 'templates')
    static_dir = os.path.join(BASE_DIR, 'static')
    load_dotenv()

app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)

app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "financas-secret-key-local")

database_url = os.environ.get("DATABASE_URL")
if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DATABASE_PATH.as_posix()}"

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = { "pool_pre_ping": True, "pool_recycle": 300 }

csrf = CSRFProtect(app)
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=True)
    last_login = db.Column(db.DateTime, nullable=True)
    movimentacoes = db.relationship('Movimentacao', backref='user', lazy=True, cascade="all, delete-orphan")
    contas = db.relationship('ContaPagar', backref='user', lazy=True, cascade="all, delete-orphan")
    metas = db.relationship('MetaPatrimonial', backref='user', lazy=True, cascade="all, delete-orphan")
    investimentos = db.relationship('Investimento', backref='user', lazy=True, cascade="all, delete-orphan")
    cartoes = db.relationship('CartaoCredito', backref='user', lazy=True, cascade="all, delete-orphan")
    despesas_cartao = db.relationship('DespesaCartao', backref='user', lazy=True, cascade="all, delete-orphan")
    orcamentos = db.relationship('OrcamentoMensal', backref='user', lazy=True, cascade="all, delete-orphan")
    dividas = db.relationship('Divida', backref='user', lazy=True, cascade="all, delete-orphan")

class Categoria(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False)
    tipo = db.Column(db.String(50), nullable=False)

class OrcamentoMensal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    categoria = db.Column(db.String(50), nullable=False)
    limite = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)

class Movimentacao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    descricao = db.Column(db.String(160), nullable=False)
    categoria = db.Column(db.String(50), nullable=False) 
    valor = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    data_registro = db.Column(db.Date, nullable=False, default=get_today_br)

class ContaPagar(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    descricao = db.Column(db.String(160), nullable=False)
    categoria = db.Column(db.String(50), nullable=False) 
    valor = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    data_vencimento = db.Column(db.Date, nullable=False)
    pago = db.Column(db.Boolean, nullable=False, default=False)
    parcela_atual = db.Column(db.Integer, nullable=False, default=1)
    total_parcelas = db.Column(db.Integer, nullable=False, default=1)
    grupo_recorrencia_id = db.Column(db.String(50), nullable=True)
    @property
    def is_fatura(self): return False

class MetaPatrimonial(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    objetivo = db.Column(db.String(100), nullable=False)
    valor_alvo = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    prazo_meses = db.Column(db.Integer, nullable=False, default=12)
    aportes = db.relationship('Investimento', backref='meta', lazy=True)

class Divida(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False, default='eu_devo') # 'eu_devo' (Minha dívida) ou 'me_devem' (Emprestei/A receber)
    descricao = db.Column(db.String(120), nullable=False)
    credor = db.Column(db.String(80), nullable=True) # Banco, Financeira ou Pessoa
    valor_total = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    valor_pago = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    total_parcelas = db.Column(db.Integer, nullable=False, default=1)
    parcelas_pagas = db.Column(db.Integer, nullable=False, default=0)
    valor_parcela = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    data_vencimento = db.Column(db.Date, nullable=True)
    quitada = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=True)
    valor_acordo = db.Column(db.Numeric(12, 2), nullable=True) # Oferta Serasa / Acordo Certo
    condicoes_acordo = db.Column(db.String(150), nullable=True) # Ex: À vista no PIX com 80% de desconto
    validade_acordo = db.Column(db.Date, nullable=True) # Data limite da oferta
    link_acordo = db.Column(db.String(255), nullable=True) # Link do Serasa / Portal
    economia_gerada = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO) # Total economizado ao liquidar

    @property
    def saldo_devedor(self):
        restante = to_decimal(self.valor_total) - to_decimal(self.valor_pago)
        return restante if restante > ZERO else ZERO

    @property
    def pct_pago(self):
        total = to_decimal(self.valor_total)
        if total <= ZERO: return 100
        pct = (to_decimal(self.valor_pago) / total) * 100
        return int(min(100, max(0, pct)))

    @property
    def tem_acordo(self):
        return self.valor_acordo is not None and to_decimal(self.valor_acordo) > ZERO and not self.quitada

    @property
    def desconto_acordo_pct(self):
        if not self.tem_acordo or to_decimal(self.valor_total) <= ZERO: return 0
        diff = to_decimal(self.valor_total) - to_decimal(self.valor_acordo)
        if diff <= ZERO: return 0
        return int((diff / to_decimal(self.valor_total)) * 100)

    @property
    def economia_acordo(self):
        if not self.tem_acordo: return ZERO
        diff = to_decimal(self.valor_total) - to_decimal(self.valor_acordo)
        return diff if diff > ZERO else ZERO

class Investimento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    ativo = db.Column(db.String(50), nullable=False)
    tipo = db.Column(db.String(50), nullable=False)
    taxa_rendimento = db.Column(db.String(100), nullable=True)
    valor_aporte = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    valor_atual = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    data_aporte = db.Column(db.Date, nullable=False, default=get_today_br)
    meta_id = db.Column(db.Integer, db.ForeignKey('meta_patrimonial.id'), nullable=True)
    resgatado = db.Column(db.Boolean, nullable=False, default=False)

class CartaoCredito(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    nome = db.Column(db.String(50), nullable=False)
    limite = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    dia_fechamento = db.Column(db.Integer, nullable=False, default=5)
    dia_vencimento = db.Column(db.Integer, nullable=False, default=10)
    despesas = db.relationship('DespesaCartao', backref='cartao', lazy=True, cascade="all, delete-orphan")

class DespesaCartao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    descricao = db.Column(db.String(160), nullable=False)
    valor = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    data_compra = db.Column(db.Date, nullable=False)
    mes_fatura = db.Column(db.Integer, nullable=False)
    ano_fatura = db.Column(db.Integer, nullable=False)
    parcela_atual = db.Column(db.Integer, nullable=False, default=1)
    total_parcelas = db.Column(db.Integer, nullable=False, default=1)
    categoria = db.Column(db.String(50), nullable=False, default="Outros")
    pago = db.Column(db.Boolean, nullable=False, default=False)
    cartao_id = db.Column(db.Integer, db.ForeignKey('cartao_credito.id'), nullable=False)
    grupo_id = db.Column(db.String(50), nullable=True)

class FaturaVirtual:
    def __init__(self, cartao_id, nome_cartao, mes, ano, dia_vencimento, despesas):
        self.id = f"fat_{cartao_id}_{mes}_{ano}"
        self.cartao_id = cartao_id
        self.descricao = f"Fatura {nome_cartao}"
        self.categoria = "Cartão de Crédito"
        self.valor = sum([to_decimal(d.valor) for d in despesas])
        self.pago = len(despesas) > 0 and all([d.pago for d in despesas])
        self.mes = mes
        self.ano = ano
        self.total_parcelas = 1
        self.parcela_atual = 1
        self.is_fatura = True
        try:
            self.data_vencimento = date(ano, mes, dia_vencimento)
        except ValueError:
            _, last_day = calendar.monthrange(ano, mes)
            self.data_vencimento = date(ano, mes, min(dia_vencimento, last_day))

def to_decimal(value: object) -> Decimal:
    if value in (None, ""): return ZERO
    val_str = str(value).replace("R$", "").replace(" ", "")
    if "," in val_str: val_str = val_str.replace(".", "").replace(",", ".")
    return Decimal(val_str).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

@app.template_filter("brl")
def brl_filter(value) -> str:
    try: dec_val = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except: dec_val = ZERO
    prefix = "- R$ " if dec_val < 0 else "R$ "
    return prefix + f"{abs(dec_val):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

@app.template_filter("money_input")
def money_input_filter(value) -> str:
    dec_val = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{dec_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

@app.template_filter("datetime_br")
def datetime_br_filter(dt):
    if not dt: return "-"
    try:
        br_tz = pytz.timezone('America/Sao_Paulo')
        if hasattr(dt, 'tzinfo') and dt.tzinfo is not None:
            dt = dt.astimezone(br_tz)
        else:
            utc_tz = pytz.timezone('UTC')
            dt = utc_tz.localize(dt).astimezone(br_tz)
        return dt.strftime("%d/%m/%Y às %H:%M")
    except Exception:
        return dt.strftime("%d/%m/%Y %H:%M")

def adicionar_meses(orig_date: date, months: int) -> date:
    target_month = orig_date.month + months
    target_year = orig_date.year + (target_month - 1) // 12
    target_month = (target_month - 1) % 12 + 1
    target_day = min(orig_date.day, [31, 29 if target_year % 4 == 0 and (target_year % 100 != 0 or target_year % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][target_month - 1])
    return date(target_year, target_month, target_day)

def calcular_fatura(data_compra: date, dia_fechamento: int, parcela_n: int) -> tuple[int, int]:
    dt = adicionar_meses(data_compra, parcela_n)
    if data_compra.day >= dia_fechamento: dt = adicionar_meses(dt, 1)
    return dt.month, dt.year

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session: return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session: return redirect(url_for("login"))
        if not session.get("is_admin"): return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated_function

def normal_user_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session: return redirect(url_for("login"))
        if session.get("is_admin"): return redirect(url_for("configuracoes"))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/sw.js')
def sw(): return app.send_static_file('sw.js')

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username").strip()
        senha = request.form.get("senha")
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, senha):
            user.last_login = datetime.utcnow()
            db.session.commit()
            session.permanent = True
            session["user_id"] = user.id
            session["username"] = user.username
            session["is_admin"] = user.is_admin
            if user.is_admin: return redirect(url_for("configuracoes"))
            return redirect(url_for("dashboard"))
        else:
            flash("Usuário ou senha incorretos.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/", methods=["GET"])
@normal_user_required
def dashboard():
    hoje = get_today_br()
    uid = session["user_id"]
    view_mode = request.args.get("view", "mensal")
    selected_month = int(request.args.get("month", hoje.month))
    selected_year = int(request.args.get("year", hoje.year))
    current_tab = request.args.get("tab", "tab-visao")

    categorias_despesa = Categoria.query.filter(Categoria.tipo.like('despesa%')).order_by(Categoria.nome.asc()).all()
    categorias_receita = Categoria.query.filter_by(tipo='receita').order_by(Categoria.nome.asc()).all()
    cartoes = CartaoCredito.query.filter_by(user_id=uid).all()

    if view_mode == "mensal":
        first_day = date(selected_year, selected_month, 1)
        _, last_d = calendar.monthrange(selected_year, selected_month)
        last_day = date(selected_year, selected_month, last_d)
    else:
        first_day = date(selected_year, 1, 1)
        last_day = date(selected_year, 12, 31)

    mov_query = Movimentacao.query.filter(Movimentacao.user_id==uid, Movimentacao.data_registro >= first_day, Movimentacao.data_registro <= last_day)
    contas_query = ContaPagar.query.filter(ContaPagar.user_id==uid, ContaPagar.data_vencimento >= first_day, ContaPagar.data_vencimento <= last_day)
    inv_query = Investimento.query.filter(Investimento.user_id==uid, Investimento.data_aporte >= first_day, Investimento.data_aporte <= last_day)
    
    if view_mode == "mensal":
        despesas_cartao = DespesaCartao.query.filter_by(user_id=uid, mes_fatura=selected_month, ano_fatura=selected_year).all()
    else:
        despesas_cartao = DespesaCartao.query.filter_by(user_id=uid, ano_fatura=selected_year).all()

    movimentacoes = mov_query.order_by(Movimentacao.data_registro.desc()).all()
    contas = contas_query.order_by(ContaPagar.data_vencimento.asc()).all()
    investimentos_mes = inv_query.order_by(Investimento.data_aporte.desc()).all()
    carteira_ativa = Investimento.query.filter_by(user_id=uid, resgatado=False).order_by(Investimento.data_aporte.desc()).all()
    metas_db = MetaPatrimonial.query.filter_by(user_id=uid).all()

    faturas_virtuais = []
    for cartao in cartoes:
        if view_mode == "mensal":
            desp_cartao = [dc for dc in despesas_cartao if dc.cartao_id == cartao.id]
            if desp_cartao:
                faturas_virtuais.append(FaturaVirtual(cartao.id, cartao.nome, selected_month, selected_year, cartao.dia_vencimento, desp_cartao))
        else:
            desp_by_mes = {}
            for dc in despesas_cartao:
                if dc.cartao_id == cartao.id: desp_by_mes.setdefault(dc.mes_fatura, []).append(dc)
            for mes, desps in desp_by_mes.items():
                faturas_virtuais.append(FaturaVirtual(cartao.id, cartao.nome, mes, selected_year, cartao.dia_vencimento, desps))
    
    itens_cronograma = list(contas) + faturas_virtuais
    itens_cronograma.sort(key=lambda x: x.data_vencimento)

    alertas = []
    vencidas = sum(1 for c in itens_cronograma if not c.pago and c.data_vencimento < hoje)
    vencendo_hoje = sum(1 for c in itens_cronograma if not c.pago and c.data_vencimento == hoje)
    if vencidas > 0: alertas.append(f"🚨 Atenção: Você tem {vencidas} conta(s) em atraso!")
    if vencendo_hoje > 0: alertas.append(f"⚠️ Lembrete: Você tem {vencendo_hoje} conta(s) a vencer hoje!")

    todas_despesas_pendentes = DespesaCartao.query.filter_by(user_id=uid, pago=False).all()
    cartoes_info = []
    for c in cartoes:
        uso = sum([to_decimal(d.valor) for d in todas_despesas_pendentes if d.cartao_id == c.id])
        pct = (uso / c.limite * 100) if c.limite > 0 else 0
        cartoes_info.append({ 'nome': c.nome, 'limite': c.limite, 'uso': uso, 'pct': float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) })

    metas_progresso = []
    for meta in metas_db:
        aportes_ativos_meta = [i for i in carteira_ativa if i.meta_id == meta.id]
        total_acumulado = sum([to_decimal(i.valor_atual) for i in aportes_ativos_meta])
        pct = (total_acumulado / meta.valor_alvo * Decimal("100")) if meta.valor_alvo > ZERO else ZERO
        valor_restante = meta.valor_alvo - total_acumulado
        sugestao_mensal = (valor_restante / Decimal(meta.prazo_meses)) if (valor_restante > ZERO and meta.prazo_meses > 0) else ZERO
        metas_progresso.append({
            'id': meta.id, 'objetivo': meta.objetivo, 'valor_alvo': meta.valor_alvo,
            'total_acumulado': total_acumulado, 'pct': float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)),
            'prazo_meses': meta.prazo_meses, 'sugestao_mensal': sugestao_mensal
        })

    total_receitas = sum([to_decimal(m.valor) for m in movimentacoes])
    total_investido_mes = sum([to_decimal(i.valor_aporte) for i in investimentos_mes])
    total_contas_pendentes = sum([to_decimal(c.valor) for c in contas if not c.pago]) + sum([to_decimal(dc.valor) for dc in despesas_cartao if not dc.pago])
    total_contas_pagas = sum([to_decimal(c.valor) for c in contas if c.pago]) + sum([to_decimal(dc.valor) for dc in despesas_cartao if dc.pago])

    saldo_consolidado = total_receitas - total_contas_pagas - total_investido_mes
    patrimonio_total_acumulado = sum([to_decimal(i.valor_atual) for i in carteira_ativa])

    gastos_por_categoria = {}
    for c in contas: gastos_por_categoria[c.categoria] = gastos_por_categoria.get(c.categoria, ZERO) + to_decimal(c.valor)
    for dc in despesas_cartao: gastos_por_categoria[dc.categoria] = gastos_por_categoria.get(dc.categoria, ZERO) + to_decimal(dc.valor)
    chart_labels = list(gastos_por_categoria.keys())
    chart_data = [float(val) for val in gastos_por_categoria.values()]

    receitas_por_categoria = {}
    for m in movimentacoes: receitas_por_categoria[m.categoria] = receitas_por_categoria.get(m.categoria, ZERO) + to_decimal(m.valor)
    chart_labels_receitas = list(receitas_por_categoria.keys())
    chart_data_receitas = [float(val) for val in receitas_por_categoria.values()]

    orcamentos_db = OrcamentoMensal.query.filter_by(user_id=uid).all()
    orcamentos_progresso = []
    for orc in orcamentos_db:
        gasto_cat = gastos_por_categoria.get(orc.categoria, ZERO)
        pct = (gasto_cat / orc.limite * 100) if orc.limite > 0 else 0
        orcamentos_progresso.append({
            'id': orc.id, 'categoria': orc.categoria, 'limite': orc.limite, 
            'gasto': gasto_cat, 'pct': float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        })

    anual_receitas = [0.0] * 12
    anual_despesas = [0.0] * 12
    if view_mode == "anual":
        for m_item in movimentacoes:
            if m_item.data_registro: anual_receitas[m_item.data_registro.month - 1] += float(to_decimal(m_item.valor))
        for c_item in contas:
            if c_item.data_vencimento: anual_despesas[c_item.data_vencimento.month - 1] += float(to_decimal(c_item.valor))
        for dc_item in despesas_cartao:
            if dc_item.mes_fatura: anual_despesas[dc_item.mes_fatura - 1] += float(to_decimal(dc_item.valor))

    dividas_db = Divida.query.filter_by(user_id=uid).order_by(Divida.quitada.asc(), Divida.id.desc()).all()
    minhas_dividas = [d for d in dividas_db if d.tipo == 'eu_devo']
    total_devo_original = sum([to_decimal(d.valor_total) for d in minhas_dividas])
    total_devo_pago = sum([to_decimal(d.valor_pago) for d in minhas_dividas])
    total_devo_saldo = sum([d.saldo_devedor for d in minhas_dividas if not d.quitada])
    pct_devo_pago = int((total_devo_pago / total_devo_original * 100)) if total_devo_original > ZERO else 0

    me_devem_dividas = [d for d in dividas_db if d.tipo == 'me_devem']
    total_receber_original = sum([to_decimal(d.valor_total) for d in me_devem_dividas])
    total_receber_pago = sum([to_decimal(d.valor_pago) for d in me_devem_dividas])
    total_receber_saldo = sum([d.saldo_devedor for d in me_devem_dividas if not d.quitada])
    pct_receber_pago = int((total_receber_pago / total_receber_original * 100)) if total_receber_original > ZERO else 0

    total_ofertas_acordo = sum([1 for d in minhas_dividas if d.tem_acordo])
    total_economia_potencial = sum([d.economia_acordo for d in minhas_dividas if d.tem_acordo])
    total_economia_alcancada = sum([to_decimal(d.economia_gerada) for d in dividas_db if d.quitada and to_decimal(d.economia_gerada) > ZERO])

    meses_nomes = {1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril", 5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto", 9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro"}

    return render_template(
        "dashboard.html", movimentacoes=movimentacoes, itens_cronograma=itens_cronograma, carteira_ativa=carteira_ativa,
        metas_progresso=metas_progresso, orcamentos_progresso=orcamentos_progresso, total_receitas=total_receitas, total_investido=total_investido_mes,
        total_contas_pendentes=total_contas_pendentes, total_contas_pagas=total_contas_pagas, alertas=alertas, cartoes_info=cartoes_info,
        saldo_consolidado=saldo_consolidado, patrimonio_total_acumulado=patrimonio_total_acumulado,
        chart_labels=chart_labels, chart_data=chart_data, 
        chart_labels_receitas=chart_labels_receitas, chart_data_receitas=chart_data_receitas,
        view_mode=view_mode, selected_month=selected_month, selected_year=selected_year, meses_nomes=meses_nomes, hoje=hoje,
        categorias_despesa=categorias_despesa, categorias_receita=categorias_receita, cartoes=cartoes, despesas_cartao=despesas_cartao, 
        current_tab=current_tab, anual_receitas=anual_receitas, anual_despesas=anual_despesas, metas=metas_db,
        dividas=dividas_db, minhas_dividas=minhas_dividas, me_devem_dividas=me_devem_dividas,
        total_devo_original=total_devo_original, total_devo_pago=total_devo_pago,
        total_devo_saldo=total_devo_saldo, pct_devo_pago=pct_devo_pago,
        total_receber_original=total_receber_original, total_receber_pago=total_receber_pago,
        total_receber_saldo=total_receber_saldo, pct_receber_pago=pct_receber_pago,
        total_ofertas_acordo=total_ofertas_acordo, total_economia_potencial=total_economia_potencial,
        total_economia_alcancada=total_economia_alcancada
    )

@app.route("/orcamento/auto", methods=["POST"])
@normal_user_required
def auto_orcamento():
    try: renda = Decimal(request.form.get("renda_base_hidden", "0"))
    except: renda = ZERO

    perfil = request.form.get("perfil_orcamento_hidden")
    if renda <= ZERO:
        flash("Informe uma renda válida para aplicar o Orçamento Automático.", "error")
        return redirect(url_for("dashboard", tab="tab-visao"))

    if perfil == 'aposentadoria': p_ess, p_laz, p_fut = Decimal('0.40'), Decimal('0.20'), Decimal('0.40')
    elif perfil == 'dividas': p_ess, p_laz, p_fut = Decimal('0.60'), Decimal('0.10'), Decimal('0.30')
    else: p_ess, p_laz, p_fut = Decimal('0.50'), Decimal('0.30'), Decimal('0.20')

    teto_ess, teto_laz, teto_fut = renda * p_ess, renda * p_laz, renda * p_fut

    cats = Categoria.query.filter(Categoria.tipo.like('despesa%')).all()
    cat_ess = [c for c in cats if 'essencial' in c.tipo or c.tipo == 'despesa']
    cat_laz = [c for c in cats if 'lazer' in c.tipo]
    cat_fut = [c for c in cats if 'futuro' in c.tipo]

    def distribuir(lista_cats, valor_total):
        if not lista_cats: return
        v_cat = (valor_total / len(lista_cats)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        for c in lista_cats:
            orc = OrcamentoMensal.query.filter_by(user_id=session["user_id"], categoria=c.nome).first()
            if orc: orc.limite = v_cat
            else: db.session.add(OrcamentoMensal(user_id=session["user_id"], categoria=c.nome, limite=v_cat))

    distribuir(cat_ess, teto_ess)
    distribuir(cat_laz, teto_laz)
    distribuir(cat_fut, teto_fut)

    db.session.commit()
    flash("Orçamento Automático distribuído e salvo com sucesso!", "success")
    return redirect(url_for("dashboard", tab="tab-visao"))

@app.route("/meus_cartoes", methods=["GET"])
@normal_user_required
def meus_cartoes():
    return render_template("meus_cartoes.html", cartoes=CartaoCredito.query.filter_by(user_id=session["user_id"]).all())

@app.route("/ajuda", methods=["GET"])
@normal_user_required
def ajuda(): return render_template("ajuda.html")

@app.route("/perfil", methods=["GET", "POST"])
@normal_user_required
def perfil():
    user = User.query.get(session["user_id"])
    if request.method == "POST":
        novo_nome = request.form.get("username").strip()
        nova_senha = request.form.get("senha")
        if novo_nome != user.username and User.query.filter_by(username=novo_nome).first(): flash("Este nome de usuário já está em uso.", "error")
        else:
            user.username = novo_nome
            if nova_senha: user.password_hash = generate_password_hash(nova_senha)
            db.session.commit()
            session["username"] = user.username
            flash("Perfil atualizado com sucesso!", "success")
        return redirect(url_for("perfil"))
    return render_template("perfil.html", user=user)

@app.route("/relatorio_pdf/<int:mes>/<int:ano>")
@normal_user_required
def relatorio_pdf(mes, ano):
    uid = session["user_id"]
    if mes == 0:
        fd, ld, mes_texto = date(ano, 1, 1), date(ano, 12, 31), f"Ano Completo ({ano})"
        despesas_cartao = DespesaCartao.query.filter_by(user_id=uid, ano_fatura=ano).all()
    else:
        fd = date(ano, mes, 1)
        _, last_d = calendar.monthrange(ano, mes)
        ld, mes_texto = date(ano, mes, last_d), f"{mes:02d}/{ano}"
        despesas_cartao = DespesaCartao.query.filter_by(user_id=uid, mes_fatura=mes, ano_fatura=ano).all()
        
    mov_query = Movimentacao.query.filter(Movimentacao.user_id==uid, Movimentacao.data_registro >= fd, Movimentacao.data_registro <= ld).order_by(Movimentacao.data_registro.desc()).all()
    contas_query = ContaPagar.query.filter(ContaPagar.user_id==uid, ContaPagar.data_vencimento >= fd, ContaPagar.data_vencimento <= ld).order_by(ContaPagar.data_vencimento.asc()).all()
    inv_query = Investimento.query.filter(Investimento.user_id==uid, Investimento.data_aporte >= fd, Investimento.data_aporte <= ld).order_by(Investimento.data_aporte.desc()).all()
    
    class RelatorioItem:
        def __init__(self, data, desc, status, valor, categoria):
            self.data_vencimento = data
            self.descricao = desc
            self.pago = status
            self.valor = valor
            self.categoria = categoria

    despesas_completas = []
    for c in contas_query:
        despesas_completas.append(RelatorioItem(c.data_vencimento, c.descricao, c.pago, c.valor, c.categoria))
        
    for dc in despesas_cartao:
        despesas_completas.append(RelatorioItem(dc.data_compra, f"{dc.descricao} (Cartão {dc.cartao.nome})", dc.pago, dc.valor, dc.categoria))
        
    despesas_completas.sort(key=lambda x: x.data_vencimento)
    
    total_receitas = sum([to_decimal(m.valor) for m in mov_query])
    total_despesas_pagas = sum([to_decimal(d.valor) for d in despesas_completas if d.pago])
    total_despesas_pendentes = sum([to_decimal(d.valor) for d in despesas_completas if not d.pago])
    total_investido = sum([to_decimal(i.valor_aporte) for i in inv_query])
    
    saldo_consolidado = total_receitas - total_despesas_pagas - total_investido
    
    return render_template("relatorio.html", 
                           receitas=mov_query, 
                           despesas=despesas_completas, 
                           investimentos=inv_query,
                           mes_texto=mes_texto, 
                           ano=ano, 
                           total_receitas=total_receitas, 
                           total_despesas_pagas=total_despesas_pagas,
                           total_despesas_pendentes=total_despesas_pendentes,
                           total_investido=total_investido,
                           saldo=saldo_consolidado)

@app.route("/configuracoes", methods=["GET"])
@admin_required
def configuracoes():
    categorias_despesa = Categoria.query.filter(Categoria.tipo.like('despesa%')).order_by(Categoria.nome.asc()).all()
    categorias_receita = Categoria.query.filter_by(tipo='receita').order_by(Categoria.nome.asc()).all()
    return render_template("config.html", categorias_despesa=categorias_despesa, categorias_receita=categorias_receita, usuarios=User.query.all())

@app.route("/admin/user/add", methods=["POST"])
@admin_required
def add_user():
    username, senha = request.form.get("username").strip(), request.form.get("senha")
    if username and senha:
        if not User.query.filter_by(username=username).first():
            db.session.add(User(
                username=username, 
                password_hash=generate_password_hash(senha), 
                is_admin=(request.form.get("is_admin") == "sim"),
                created_at=datetime.utcnow()
            ))
            db.session.commit()
            flash("Usuário criado com sucesso!", "success")
        else: flash("Este nome de usuário já existe.", "error")
    return redirect(url_for("configuracoes"))

@app.route("/admin/user/<int:id>/edit", methods=["POST"])
@admin_required
def edit_user(id):
    user = User.query.get_or_404(id)
    senha = request.form.get("senha")
    if senha:
        user.password_hash = generate_password_hash(senha)
        db.session.commit()
        flash(f"Senha do usuário {user.username} atualizada!", "success")
    return redirect(url_for("configuracoes"))

@app.route("/admin/user/<int:id>/delete", methods=["POST"])
@admin_required
def delete_user(id):
    if id == session["user_id"]: flash("Operação negada.", "error")
    else:
        db.session.delete(User.query.get_or_404(id))
        db.session.commit()
    return redirect(url_for("configuracoes"))

@app.route("/categoria/add", methods=["POST"])
@admin_required
def add_categoria():
    nome = request.form.get("nome", "").strip()
    tipo_base = request.form.get("tipo", "despesa")
    if tipo_base == "despesa":
        macro = request.form.get("macro_grupo", "essencial")
        tipo_final = f"despesa_{macro}"
    else:
        tipo_final = "receita"

    if nome and not Categoria.query.filter_by(nome=nome, tipo=tipo_final).first():
        db.session.add(Categoria(nome=nome, tipo=tipo_final))
        db.session.commit()
    return redirect(url_for("configuracoes"))

@app.route("/categoria/<int:id>/edit", methods=["POST"])
@admin_required
def edit_categoria(id):
    cat = Categoria.query.get_or_404(id)
    old_nome = cat.nome
    novo_nome = request.form.get("nome", "").strip()
    if "despesa" in cat.tipo:
        macro = request.form.get("macro_grupo", "essencial")
        cat.tipo = f"despesa_{macro}"
    if novo_nome and novo_nome != old_nome:
        if not Categoria.query.filter(Categoria.nome == novo_nome, Categoria.tipo == cat.tipo, Categoria.id != id).first():
            cat.nome = novo_nome
            ContaPagar.query.filter_by(categoria=old_nome).update({"categoria": novo_nome})
            Movimentacao.query.filter_by(categoria=old_nome).update({"categoria": novo_nome})
            DespesaCartao.query.filter_by(categoria=old_nome).update({"categoria": novo_nome})
            OrcamentoMensal.query.filter_by(categoria=old_nome).update({"categoria": novo_nome})
    db.session.commit()
    flash("Categoria atualizada com sucesso!", "success")
    return redirect(url_for("configuracoes"))

@app.route("/categoria/<int:id>/delete", methods=["POST"])
@admin_required
def delete_categoria(id):
    db.session.delete(Categoria.query.get_or_404(id))
    db.session.commit()
    return redirect(url_for("configuracoes"))

@app.route("/orcamento/add", methods=["POST"])
@normal_user_required
def add_orcamento():
    categoria, limite = request.form.get("categoria"), to_decimal(request.form.get("limite"))
    if categoria and limite > ZERO:
        orc = OrcamentoMensal.query.filter_by(user_id=session["user_id"], categoria=categoria).first()
        if orc: orc.limite = limite
        else: db.session.add(OrcamentoMensal(user_id=session["user_id"], categoria=categoria, limite=limite))
        db.session.commit()
    return redirect(url_for("dashboard", tab="tab-visao"))

@app.route("/orcamento/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_orcamento(id):
    db.session.delete(OrcamentoMensal.query.filter_by(id=id, user_id=session["user_id"]).first_or_404())
    db.session.commit()
    return redirect(url_for("dashboard", tab="tab-visao"))

@app.route("/receita/add", methods=["POST"])
@normal_user_required
def add_receita():
    descricao = request.form.get("descricao", "").strip()
    categoria = request.form.get("categoria") or "Outros"
    valor, data_str = to_decimal(request.form.get("valor")), request.form.get("data")
    data_mov = datetime.strptime(data_str, "%Y-%m-%d").date() if data_str else get_today_br()
    db.session.add(Movimentacao(user_id=session["user_id"], descricao=descricao, categoria=categoria, valor=valor, data_registro=data_mov))
    db.session.commit()
    return redirect(url_for("dashboard", month=data_mov.month, year=data_mov.year, tab="tab-receitas"))

@app.route("/receita/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_receita(id):
    m = Movimentacao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    m.descricao = request.form.get("descricao", "").strip()
    m.categoria = request.form.get("categoria") or "Outros"
    m.valor = to_decimal(request.form.get("valor"))
    data_str = request.form.get("data")
    if data_str: m.data_registro = datetime.strptime(data_str, "%Y-%m-%d").date()
    db.session.commit()
    return redirect(url_for("dashboard", month=m.data_registro.month, year=m.data_registro.year, tab="tab-receitas"))

@app.route("/receita/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_receita(id):
    m = Movimentacao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    mo, yr = m.data_registro.month, m.data_registro.year
    db.session.delete(m)
    db.session.commit()
    return redirect(url_for("dashboard", month=mo, year=yr, tab="tab-receitas"))

@app.route("/conta/add", methods=["POST"])
@normal_user_required
def add_conta():
    descricao = request.form.get("descricao", "").strip()
    resp = request.form.get("responsavel", "").strip()
    if resp: descricao = f"{descricao} [Resp: {resp}]"
    
    categoria, valor_total = request.form.get("categoria", "Outros"), to_decimal(request.form.get("valor"))
    venc_str, tipo = request.form.get("data_vencimento"), request.form.get("tipo_lancamento", "unico")
    total_parc, parc_ini = int(request.form.get("total_parcelas", 1)), int(request.form.get("parcela_inicial", 1))

    if not descricao or valor_total <= ZERO or not venc_str: return redirect(url_for("dashboard", tab="tab-cronograma"))
    venc_ini = datetime.strptime(venc_str, "%Y-%m-%d").date()

    if tipo == "parcelado" and total_parc > 1:
        if parc_ini > total_parc: parc_ini = total_parc
        grp = str(uuid.uuid4())[:8]
        v_parc = (valor_total / total_parc).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        for i, num in enumerate(range(parc_ini, total_parc + 1)):
            db.session.add(ContaPagar(user_id=session["user_id"], descricao=f"{descricao} ({num}/{total_parc})", categoria=categoria, valor=v_parc, data_vencimento=adicionar_meses(venc_ini, i), pago=False, parcela_atual=num, total_parcelas=total_parc, grupo_recorrencia_id=grp))
    elif tipo == "assinatura":
        grp = "ass_" + str(uuid.uuid4())[:8]
        for i in range(60): db.session.add(ContaPagar(user_id=session["user_id"], descricao=f"{descricao} (Assinatura)", categoria=categoria, valor=valor_total, data_vencimento=adicionar_meses(venc_ini, i), pago=False, parcela_atual=i+1, total_parcelas=999, grupo_recorrencia_id=grp))
    else: db.session.add(ContaPagar(user_id=session["user_id"], descricao=descricao, categoria=categoria, valor=valor_total, data_vencimento=venc_ini, pago=False))
    db.session.commit()
    return redirect(url_for("dashboard", month=venc_ini.month, year=venc_ini.year, tab="tab-cronograma"))

@app.route("/conta/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_conta(id):
    c = ContaPagar.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    c.descricao, c.categoria, c.valor = request.form.get("descricao", "").strip(), request.form.get("categoria"), to_decimal(request.form.get("valor"))
    v_str = request.form.get("data_vencimento")
    if v_str: c.data_vencimento = datetime.strptime(v_str, "%Y-%m-%d").date()
    db.session.commit()
    return redirect(url_for("dashboard", month=c.data_vencimento.month, year=c.data_vencimento.year, tab="tab-cronograma"))

@app.route("/conta/<int:conta_id>/toggle", methods=["POST"])
@normal_user_required
def toggle_conta(conta_id):
    c = ContaPagar.query.filter_by(id=conta_id, user_id=session["user_id"]).first_or_404()
    c.pago = not c.pago
    db.session.commit()
    return redirect(url_for("dashboard", month=c.data_vencimento.month, year=c.data_vencimento.year, tab='tab-cronograma'))

@app.route("/conta/<int:conta_id>/delete", methods=["POST"])
@normal_user_required
def delete_conta(conta_id):
    c = ContaPagar.query.filter_by(id=conta_id, user_id=session["user_id"]).first_or_404()
    m, y = c.data_vencimento.month, c.data_vencimento.year
    if request.form.get("deletar_tudo") == "sim" and c.grupo_recorrencia_id: ContaPagar.query.filter_by(user_id=session["user_id"], grupo_recorrencia_id=c.grupo_recorrencia_id, pago=False).delete()
    else: db.session.delete(c)
    db.session.commit()
    return redirect(url_for("dashboard", month=m, year=y, tab='tab-cronograma'))

@app.route("/cartao/add", methods=["POST"])
@normal_user_required
def add_cartao():
    nome, limite = request.form.get("nome", "").strip(), to_decimal(request.form.get("limite"))
    if nome and limite > ZERO:
        db.session.add(CartaoCredito(user_id=session["user_id"], nome=nome, limite=limite, dia_fechamento=int(request.form.get("dia_fechamento", 5)), dia_vencimento=int(request.form.get("dia_vencimento", 10))))
        db.session.commit()
    return redirect(url_for("meus_cartoes"))

@app.route("/cartao/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_cartao(id):
    c = CartaoCredito.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    c.nome, c.limite, c.dia_fechamento, c.dia_vencimento = request.form.get("nome", "").strip(), to_decimal(request.form.get("limite")), int(request.form.get("dia_fechamento", 5)), int(request.form.get("dia_vencimento", 10))
    db.session.commit()
    return redirect(url_for("meus_cartoes"))

@app.route("/cartao/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_cartao(id):
    db.session.delete(CartaoCredito.query.filter_by(id=id, user_id=session["user_id"]).first_or_404())
    db.session.commit()
    return redirect(url_for("meus_cartoes"))

@app.route("/cartao/despesa/add", methods=["POST"])
@normal_user_required
def add_despesa_cartao():
    cid = int(request.form.get("cartao_id", 0))
    descricao = request.form.get("descricao", "").strip()
    resp = request.form.get("responsavel", "").strip()
    if resp: descricao = f"{descricao} [Resp: {resp}]"
    
    valor_t, d_str = to_decimal(request.form.get("valor")), request.form.get("data_compra")
    cat, t_parc = request.form.get("categoria") or "Outros", int(request.form.get("total_parcelas", 1))

    cartao = CartaoCredito.query.filter_by(id=cid, user_id=session["user_id"]).first_or_404()
    d_compra = datetime.strptime(d_str, "%Y-%m-%d").date() if d_str else get_today_br()
    grp = str(uuid.uuid4())[:8] if t_parc > 1 else None
    v_parc = (valor_t / t_parc).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    for i in range(t_parc):
        mf, yf = calcular_fatura(d_compra, cartao.dia_fechamento, i)
        db.session.add(DespesaCartao(user_id=session["user_id"], descricao=(f"{descricao} ({i+1}/{t_parc})" if t_parc > 1 else descricao), valor=v_parc, data_compra=d_compra, mes_fatura=mf, ano_fatura=yf, parcela_atual=i+1, total_parcelas=t_parc, categoria=cat, pago=False, cartao_id=cid, grupo_id=grp))
    db.session.commit()
    return redirect(url_for("dashboard", month=d_compra.month, year=d_compra.year, tab="tab-cartao"))

@app.route("/cartao/despesa/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_despesa_cartao(id):
    dc = DespesaCartao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    dc.descricao, dc.valor = request.form.get("descricao", "").strip(), to_decimal(request.form.get("valor"))
    dc.categoria = request.form.get("categoria") or "Outros"
    db.session.commit()
    return redirect(url_for("dashboard", month=dc.mes_fatura, year=dc.ano_fatura, tab="tab-cartao"))

@app.route("/cartao/despesa/<int:id>/toggle", methods=["POST"])
@normal_user_required
def toggle_despesa_cartao(id):
    dc = DespesaCartao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    dc.pago = not dc.pago
    db.session.commit()
    return redirect(url_for("dashboard", month=dc.mes_fatura, year=dc.ano_fatura, tab="tab-cartao"))

@app.route("/cartao/despesa/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_despesa_cartao(id):
    dc = DespesaCartao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    m, y = dc.mes_fatura, dc.ano_fatura
    if request.form.get("deletar_tudo") == "sim" and dc.grupo_id: DespesaCartao.query.filter_by(user_id=session["user_id"], grupo_recorrencia_id=dc.grupo_recorrencia_id).delete()
    else: db.session.delete(dc)
    db.session.commit()
    return redirect(url_for("dashboard", month=m, year=y, tab="tab-cartao"))

@app.route("/fatura/<int:cartao_id>/<int:mes>/<int:ano>/toggle", methods=["POST"])
@normal_user_required
def toggle_fatura(cartao_id, mes, ano):
    ds = DespesaCartao.query.filter_by(user_id=session["user_id"], cartao_id=cartao_id, mes_fatura=mes, ano_fatura=ano).all()
    if ds:
        p = not all(d.pago for d in ds)
        for d in ds: d.pago = p
        db.session.commit()
    return redirect(url_for("dashboard", month=mes, year=ano, tab="tab-cronograma"))

@app.route("/investimento/add", methods=["POST"])
@normal_user_required
def add_investimento():
    meta_id = request.form.get("meta_id")
    data_ap = datetime.strptime(request.form.get("data_aporte"), "%Y-%m-%d").date() if request.form.get("data_aporte") else get_today_br()
    v = to_decimal(request.form.get("valor_aporte"))
    db.session.add(Investimento(user_id=session["user_id"], ativo=request.form.get("ativo", "").strip().upper(), tipo=request.form.get("tipo", "Renda Fixa"), taxa_rendimento=request.form.get("taxa_rendimento", "").strip(), valor_aporte=v, valor_atual=v, data_aporte=data_ap, meta_id=int(meta_id) if meta_id else None))
    db.session.commit()
    return redirect(url_for("dashboard", tab="tab-patrimonio"))

@app.route("/investimento/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_investimento(id):
    i = Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    i.ativo, i.tipo, i.taxa_rendimento, i.valor_aporte, i.valor_atual = request.form.get("ativo", "").strip().upper(), request.form.get("tipo"), request.form.get("taxa_rendimento", "").strip(), to_decimal(request.form.get("valor_aporte")), to_decimal(request.form.get("valor_atual"))
    if request.form.get("data_aporte"): i.data_aporte = datetime.strptime(request.form.get("data_aporte"), "%Y-%m-%d").date()
    db.session.commit()
    return redirect(url_for("dashboard", tab="tab-patrimonio"))

@app.route("/investimento/<int:id>/update", methods=["POST"])
@normal_user_required
def update_investimento(id):
    inv = Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    if to_decimal(request.form.get("valor_atual")) >= ZERO:
        inv.valor_atual = to_decimal(request.form.get("valor_atual"))
        db.session.commit()
    return redirect(url_for("dashboard", tab="tab-patrimonio"))

@app.route("/investimento/<int:id>/resgatar", methods=["POST"])
@normal_user_required
def resgatar_investimento(id):
    inv = Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.add(Movimentacao(user_id=session["user_id"], descricao=f"Resgate: {inv.ativo}", categoria="Investimentos", valor=inv.valor_atual, data_registro=get_today_br()))
    inv.resgatado = True
    inv.meta_id = None 
    db.session.commit()
    return redirect(url_for("dashboard", tab="tab-patrimonio"))

@app.route("/investimento/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_investimento(id):
    db.session.delete(Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404())
    db.session.commit()
    return redirect(url_for("dashboard", tab="tab-patrimonio"))

@app.route("/meta/add", methods=["POST"])
@normal_user_required
def add_meta():
    db.session.add(MetaPatrimonial(user_id=session["user_id"], objetivo=request.form.get("objetivo", "").strip(), valor_alvo=to_decimal(request.form.get("valor_alvo")), prazo_meses=int(request.form.get("prazo_meses", 12))))
    db.session.commit()
    return redirect(url_for("dashboard", tab="tab-patrimonio"))

@app.route("/meta/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_meta(id):
    m = MetaPatrimonial.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    m.objetivo, m.valor_alvo, m.prazo_meses = request.form.get("objetivo", "").strip(), to_decimal(request.form.get("valor_alvo")), int(request.form.get("prazo_meses", 12))
    db.session.commit()
    return redirect(url_for("dashboard", tab="tab-patrimonio"))

@app.route("/meta/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_meta(id):
    m = MetaPatrimonial.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    for inv in m.aportes: inv.meta_id = None
    db.session.delete(m)
    db.session.commit()
    return redirect(url_for("dashboard", tab="tab-patrimonio"))

@app.route("/divida/add", methods=["POST"])
@normal_user_required
def add_divida():
    tipo = request.form.get("tipo", "eu_devo")
    descricao = request.form.get("descricao", "").strip()
    credor = request.form.get("credor", "").strip()
    valor_total = to_decimal(request.form.get("valor_total"))
    valor_pago = to_decimal(request.form.get("valor_pago"))
    total_parc = int(request.form.get("total_parcelas", 1))
    parc_pagas = int(request.form.get("parcelas_pagas", 0))
    valor_parc = to_decimal(request.form.get("valor_parcela"))
    venc_str = request.form.get("data_vencimento")
    data_venc = datetime.strptime(venc_str, "%Y-%m-%d").date() if venc_str else None

    if valor_parc <= ZERO and total_parc > 0 and valor_total > ZERO:
        valor_parc = (valor_total / Decimal(total_parc)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    quitada = (valor_pago >= valor_total and valor_total > ZERO) or (total_parc > 0 and parc_pagas >= total_parc)

    v_acordo_str = request.form.get("valor_acordo")
    valor_acordo = to_decimal(v_acordo_str) if (v_acordo_str and v_acordo_str.strip() != "") else None
    condicoes_acordo = request.form.get("condicoes_acordo", "").strip() or None
    val_acordo_str = request.form.get("validade_acordo")
    validade_acordo = datetime.strptime(val_acordo_str, "%Y-%m-%d").date() if val_acordo_str else None
    link_acordo = request.form.get("link_acordo", "").strip() or None

    if descricao and valor_total > ZERO:
        d = Divida(
            user_id=session["user_id"],
            tipo=tipo,
            descricao=descricao,
            credor=credor,
            valor_total=valor_total,
            valor_pago=valor_pago,
            total_parcelas=total_parc,
            parcelas_pagas=parc_pagas,
            valor_parcela=valor_parc,
            data_vencimento=data_venc,
            quitada=quitada,
            valor_acordo=valor_acordo,
            condicoes_acordo=condicoes_acordo,
            validade_acordo=validade_acordo,
            link_acordo=link_acordo
        )
        db.session.add(d)
        db.session.commit()
        flash("Dívida/Empréstimo registrado com sucesso!", "success")
    return redirect(url_for("dashboard", tab="tab-dividas"))

@app.route("/divida/<int:id>/pagar", methods=["POST"])
@normal_user_required
def amortizar_divida(id):
    d = Divida.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    valor_abatimento = to_decimal(request.form.get("valor_abater"))
    marcar_quitada = request.form.get("marcar_quitada") == "sim"

    if marcar_quitada:
        d.valor_pago = d.valor_total
        d.parcelas_pagas = d.total_parcelas
        d.quitada = True
        flash(f"Parabéns! '{d.descricao}' foi marcada como 100% quitada!", "success")
    elif valor_abatimento > ZERO:
        d.valor_pago = to_decimal(d.valor_pago) + valor_abatimento
        if d.parcelas_pagas < d.total_parcelas:
            d.parcelas_pagas += 1
        if d.valor_pago >= d.valor_total:
            d.quitada = True
            flash(f"Sensacional! '{d.descricao}' foi totalmente liquidada!", "success")
        else:
            flash(f"Abatimento de {brl_filter(valor_abatimento)} registrado com sucesso!", "success")
    
    db.session.commit()
    return redirect(url_for("dashboard", tab="tab-dividas"))

@app.route("/divida/<int:id>/liquidar_acordo", methods=["POST"])
@normal_user_required
def liquidar_acordo_divida(id):
    d = Divida.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    if d.valor_acordo and to_decimal(d.valor_acordo) > ZERO:
        economia = to_decimal(d.valor_total) - to_decimal(d.valor_acordo)
        d.economia_gerada = economia if economia > ZERO else ZERO
        d.valor_pago = d.valor_acordo
        d.parcelas_pagas = d.total_parcelas
        d.quitada = True
        db.session.commit()
        flash(f"🎉 Acordo Aceito com Sucesso! Você liquidou a dívida '{d.descricao}' por {brl_filter(d.valor_acordo)} e economizou {brl_filter(d.economia_gerada)}!", "success")
    return redirect(url_for("dashboard", tab="tab-dividas"))

@app.route("/divida/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_divida(id):
    d = Divida.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    d.tipo = request.form.get("tipo", d.tipo)
    d.descricao = request.form.get("descricao", "").strip() or d.descricao
    d.credor = request.form.get("credor", "").strip()
    d.valor_total = to_decimal(request.form.get("valor_total"))
    d.valor_pago = to_decimal(request.form.get("valor_pago"))
    d.total_parcelas = int(request.form.get("total_parcelas", 1))
    d.parcelas_pagas = int(request.form.get("parcelas_pagas", 0))
    d.valor_parcela = to_decimal(request.form.get("valor_parcela"))
    venc_str = request.form.get("data_vencimento")
    if venc_str: d.data_vencimento = datetime.strptime(venc_str, "%Y-%m-%d").date()
    
    v_acordo_str = request.form.get("valor_acordo")
    d.valor_acordo = to_decimal(v_acordo_str) if (v_acordo_str and v_acordo_str.strip() != "") else None
    d.condicoes_acordo = request.form.get("condicoes_acordo", "").strip() or None
    val_acordo_str = request.form.get("validade_acordo")
    d.validade_acordo = datetime.strptime(val_acordo_str, "%Y-%m-%d").date() if val_acordo_str else None
    d.link_acordo = request.form.get("link_acordo", "").strip() or None

    d.quitada = (d.valor_pago >= d.valor_total and d.valor_total > ZERO) or (d.total_parcelas > 0 and d.parcelas_pagas >= d.total_parcelas)
    db.session.commit()
    flash("Dívida atualizada com sucesso!", "success")
    return redirect(url_for("dashboard", tab="tab-dividas"))

@app.route("/divida/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_divida(id):
    d = Divida.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.delete(d)
    db.session.commit()
    flash("Registro de dívida removido.", "info")
    return redirect(url_for("dashboard", tab="tab-dividas"))

def open_browser(): webbrowser.open("http://127.0.0.1:5005")

with app.app_context():
    db.create_all()
    try:
        from sqlalchemy import text
        # Auto-migration segura para PostgreSQL (Supabase)
        db.session.execute(text('ALTER TABLE "user" ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP'))
        db.session.execute(text('ALTER TABLE "user" ADD COLUMN IF NOT EXISTS last_login TIMESTAMP WITH TIME ZONE'))
        db.session.execute(text('ALTER TABLE divida ADD COLUMN IF NOT EXISTS valor_acordo NUMERIC(12, 2)'))
        db.session.execute(text('ALTER TABLE divida ADD COLUMN IF NOT EXISTS condicoes_acordo VARCHAR(150)'))
        db.session.execute(text('ALTER TABLE divida ADD COLUMN IF NOT EXISTS validade_acordo DATE'))
        db.session.execute(text('ALTER TABLE divida ADD COLUMN IF NOT EXISTS link_acordo VARCHAR(255)'))
        db.session.execute(text('ALTER TABLE divida ADD COLUMN IF NOT EXISTS economia_gerada NUMERIC(12, 2) DEFAULT 0.00'))
        db.session.commit()
    except Exception:
        db.session.rollback()
        # Fallback para SQLite
        try:
            db.session.execute(text('ALTER TABLE user ADD COLUMN created_at DATETIME'))
            db.session.commit()
        except Exception: db.session.rollback()
        try:
            db.session.execute(text('ALTER TABLE user ADD COLUMN last_login DATETIME'))
            db.session.commit()
        except Exception: db.session.rollback()
        for col, col_t in [('valor_acordo', 'NUMERIC(12, 2)'), ('condicoes_acordo', 'VARCHAR(150)'), ('validade_acordo', 'DATE'), ('link_acordo', 'VARCHAR(255)'), ('economia_gerada', 'NUMERIC(12, 2)')]:
            try:
                db.session.execute(text(f'ALTER TABLE divida ADD COLUMN {col} {col_t}'))
                db.session.commit()
            except Exception: db.session.rollback()

    if User.query.count() == 0:
        db.session.add(User(username=os.environ.get("ADMIN_USERNAME", "admin"), password_hash=generate_password_hash(os.environ.get("ADMIN_PASSWORD", "senha_segura_123")), is_admin=True, created_at=datetime.utcnow()))
        db.session.commit()
    if Categoria.query.count() == 0:
        for n, t in [('Moradia', 'despesa_essencial'), ('Transporte', 'despesa_essencial'), ('Lazer', 'despesa_lazer'), ('Dívida Terceiros', 'despesa_futuro'), ('Outros', 'despesa_essencial'), ('Salário', 'receita'), ('Renda Extra', 'receita'), ('Investimentos', 'receita')]: db.session.add(Categoria(nome=n, tipo=t))
        db.session.commit()

if __name__ == "__main__":
    Timer(1.5, open_browser).start()
    app.run(host="0.0.0.0", port=5005, debug=False)