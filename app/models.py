from __future__ import annotations
from datetime import datetime, date, timezone
from decimal import Decimal, ROUND_HALF_UP
import calendar
import pytz
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
ZERO = Decimal("0.00")

def get_today_br() -> date:
    return datetime.now(pytz.timezone('America/Sao_Paulo')).date()

def to_decimal(value: object) -> Decimal:
    if value in (None, ""):
        return ZERO
    val_str = str(value).replace("R$", "").replace(" ", "")
    if "," in val_str:
        val_str = val_str.replace(".", "").replace(",", ".")
    try:
        return Decimal(val_str).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return ZERO

class User(db.Model):
    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=True)
    last_login = db.Column(db.DateTime, nullable=True)

    movimentacoes = db.relationship('Movimentacao', backref='user', lazy=True, cascade="all, delete-orphan")
    contas = db.relationship('ContaPagar', backref='user', lazy=True, cascade="all, delete-orphan")
    metas = db.relationship('MetaPatrimonial', backref='user', lazy=True, cascade="all, delete-orphan")
    investimentos = db.relationship('Investimento', backref='user', lazy=True, cascade="all, delete-orphan")
    cartoes = db.relationship('CartaoCredito', backref='user', lazy=True, cascade="all, delete-orphan")
    despesas_cartao = db.relationship('DespesaCartao', backref='user', lazy=True, cascade="all, delete-orphan")
    orcamentos = db.relationship('OrcamentoMensal', backref='user', lazy=True, cascade="all, delete-orphan")
    dividas = db.relationship('Divida', backref='user', lazy=True, cascade="all, delete-orphan")
    contas_bancarias = db.relationship('ContaBancaria', backref='user', lazy=True, cascade="all, delete-orphan")
    transferencias = db.relationship('TransferenciaInterna', backref='user', lazy=True, cascade="all, delete-orphan")

class Categoria(db.Model):
    __tablename__ = "categoria"
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False)
    tipo = db.Column(db.String(50), nullable=False)

class OrcamentoMensal(db.Model):
    __tablename__ = "orcamento_mensal"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    categoria = db.Column(db.String(50), nullable=False)
    limite = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)

class Movimentacao(db.Model):
    __tablename__ = "movimentacao"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    conta_bancaria_id = db.Column(db.Integer, db.ForeignKey('conta_bancaria.id'), nullable=True)
    descricao = db.Column(db.String(160), nullable=False)
    categoria = db.Column(db.String(50), nullable=False)
    valor = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    data_registro = db.Column(db.Date, nullable=False, default=get_today_br)
    anexo_arquivo = db.Column(db.String(120), nullable=True)
    anexo_nome = db.Column(db.String(160), nullable=True)

class ContaPagar(db.Model):
    __tablename__ = "conta_pagar"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    conta_bancaria_id = db.Column(db.Integer, db.ForeignKey('conta_bancaria.id'), nullable=True)
    descricao = db.Column(db.String(160), nullable=False)
    categoria = db.Column(db.String(50), nullable=False)
    valor = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    data_vencimento = db.Column(db.Date, nullable=False)
    pago = db.Column(db.Boolean, nullable=False, default=False)
    parcela_atual = db.Column(db.Integer, nullable=False, default=1)
    total_parcelas = db.Column(db.Integer, nullable=False, default=1)
    grupo_recorrencia_id = db.Column(db.String(50), nullable=True)

    @property
    def is_fatura(self) -> bool:
        return False


class RegraCategoria(db.Model):
    """Palavra-chave que define a categoria automaticamente ao lançar uma despesa/receita."""
    __tablename__ = "regra_categoria"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    palavra_chave = db.Column(db.String(60), nullable=False)
    categoria = db.Column(db.String(50), nullable=False)


class PatrimonioSnapshot(db.Model):
    """Foto diária do patrimônio líquido, usada no gráfico de evolução."""
    __tablename__ = "patrimonio_snapshot"
    __table_args__ = (db.UniqueConstraint('user_id', 'data', name='uq_patrimonio_user_data'),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    data = db.Column(db.Date, nullable=False)
    valor = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)

class MetaPatrimonial(db.Model):
    __tablename__ = "meta_patrimonial"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    objetivo = db.Column(db.String(100), nullable=False)
    valor_alvo = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    prazo_meses = db.Column(db.Integer, nullable=False, default=12)
    aportes = db.relationship('Investimento', backref='meta', lazy=True)

class Investimento(db.Model):
    __tablename__ = "investimento"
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
    conta_bancaria_id = db.Column(db.Integer, db.ForeignKey('conta_bancaria.id'), nullable=True)

class Bem(db.Model):
    """Bem de valor (imóvel, veículo): ativo do patrimônio pelo valor de mercado atual, sem rendimento nem conta."""
    __tablename__ = "bem"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    descricao = db.Column(db.String(80), nullable=False)
    tipo = db.Column(db.String(20), nullable=False, default='Outro')
    valor_atual = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    atualizado_em = db.Column(db.Date, nullable=False, default=get_today_br)


class CartaoCredito(db.Model):
    __tablename__ = "cartao_credito"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    nome = db.Column(db.String(50), nullable=False)
    limite = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    dia_fechamento = db.Column(db.Integer, nullable=False, default=5)
    dia_vencimento = db.Column(db.Integer, nullable=False, default=10)
    conta_pagamento_id = db.Column(db.Integer, db.ForeignKey('conta_bancaria.id'), nullable=True)
    despesas = db.relationship('DespesaCartao', backref='cartao', lazy=True, cascade="all, delete-orphan")

class DespesaCartao(db.Model):
    __tablename__ = "despesa_cartao"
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

class Divida(db.Model):
    __tablename__ = "divida"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False, default='eu_devo')
    descricao = db.Column(db.String(120), nullable=False)
    credor = db.Column(db.String(80), nullable=True)
    valor_total = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    valor_pago = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    total_parcelas = db.Column(db.Integer, nullable=False, default=1)
    parcelas_pagas = db.Column(db.Integer, nullable=False, default=0)
    valor_parcela = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    data_vencimento = db.Column(db.Date, nullable=True)
    quitada = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=True)
    valor_acordo = db.Column(db.Numeric(12, 2), nullable=True)
    condicoes_acordo = db.Column(db.String(150), nullable=True)
    validade_acordo = db.Column(db.Date, nullable=True)
    link_acordo = db.Column(db.String(255), nullable=True)
    economia_gerada = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)

    @property
    def saldo_devedor(self) -> Decimal:
        restante = to_decimal(self.valor_total) - to_decimal(self.valor_pago)
        return restante if restante > ZERO else ZERO

    @property
    def pct_pago(self) -> int:
        total = to_decimal(self.valor_total)
        if total <= ZERO:
            return 100
        pct = (to_decimal(self.valor_pago) / total) * 100
        return int(min(100, max(0, pct)))

    @property
    def tem_acordo(self) -> bool:
        return self.valor_acordo is not None and to_decimal(self.valor_acordo) > ZERO and not self.quitada

    @property
    def desconto_acordo_pct(self) -> int:
        if not self.tem_acordo or to_decimal(self.valor_total) <= ZERO:
            return 0
        diff = to_decimal(self.valor_total) - to_decimal(self.valor_acordo)
        if diff <= ZERO:
            return 0
        return int((diff / to_decimal(self.valor_total)) * 100)

    @property
    def economia_acordo(self) -> Decimal:
        if not self.tem_acordo:
            return ZERO
        diff = to_decimal(self.valor_total) - to_decimal(self.valor_acordo)
        return diff if diff > ZERO else ZERO

class FaturaVirtual:
    def __init__(self, cartao_id: int, nome_cartao: str, mes: int, ano: int, dia_vencimento: int, despesas: list[DespesaCartao]):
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
        # Dia 31 em mês de 30 dias vira o último dia do mês; dias fora de 1-31 nunca quebram a página.
        _, last_day = calendar.monthrange(ano, mes)
        self.data_vencimento = date(ano, mes, min(max(dia_vencimento, 1), last_day))


class ContaBancaria(db.Model):
    __tablename__ = "conta_bancaria"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    nome = db.Column(db.String(80), nullable=False)
    tipo = db.Column(db.String(40), nullable=False, default="corrente")
    instituicao = db.Column(db.String(60), nullable=True)
    saldo_inicial = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    cor = db.Column(db.String(20), nullable=False, default="#2563eb")
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=True)

    movimentacoes = db.relationship('Movimentacao', backref='conta', lazy=True)
    contas_pagar = db.relationship('ContaPagar', backref='conta', lazy=True)
    transferencias_enviadas = db.relationship(
        'TransferenciaInterna',
        foreign_keys='TransferenciaInterna.conta_origem_id',
        backref='conta_origem',
        lazy=True,
        cascade="all, delete-orphan"
    )
    transferencias_recebidas = db.relationship(
        'TransferenciaInterna',
        foreign_keys='TransferenciaInterna.conta_destino_id',
        backref='conta_destino',
        lazy=True,
        cascade="all, delete-orphan"
    )

    @property
    def saldo_atual(self) -> Decimal:
        rec = sum([to_decimal(m.valor) for m in self.movimentacoes])
        desp = sum([to_decimal(c.valor) for c in self.contas_pagar if c.pago])
        enviadas = sum([to_decimal(t.valor) for t in self.transferencias_enviadas])
        recebidas = sum([to_decimal(t.valor) for t in self.transferencias_recebidas])
        faturas_pagas = sum([
            to_decimal(dc.valor)
            for dc in DespesaCartao.query.join(CartaoCredito, DespesaCartao.cartao_id == CartaoCredito.id)
            .filter(CartaoCredito.conta_pagamento_id == self.id, DespesaCartao.pago.is_(True)).all()
        ])
        aportes = sum([
            to_decimal(i.valor_aporte)
            for i in Investimento.query.filter_by(conta_bancaria_id=self.id).all()
        ])
        return to_decimal(self.saldo_inicial) + rec - desp - enviadas + recebidas - faturas_pagas - aportes


class TransferenciaInterna(db.Model):
    __tablename__ = "transferencia_interna"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    conta_origem_id = db.Column(db.Integer, db.ForeignKey('conta_bancaria.id'), nullable=False)
    conta_destino_id = db.Column(db.Integer, db.ForeignKey('conta_bancaria.id'), nullable=False)
    valor = db.Column(db.Numeric(12, 2), nullable=False, default=ZERO)
    data_transferencia = db.Column(db.Date, nullable=False, default=get_today_br)
    descricao = db.Column(db.String(160), nullable=False, default="Transferência entre contas")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=True)

