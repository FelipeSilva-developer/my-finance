"""Validação estrita dos dados vindos de formulários.

Regra: entrada inválida responde 400 (nunca 500 nem valor zero silencioso),
e referências a registros de outro usuário respondem 404.
"""
from __future__ import annotations
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from flask import abort
from app.models import ContaBancaria, MetaPatrimonial, ZERO

_DECIMAL_RE = re.compile(r"^-?\d+(\.\d+)?$")


def parse_conta_bancaria_id(raw: str | None, user_id: int) -> int | None:
    """Id de conta bancária do formulário. None se vazio; 404 se não for do usuário."""
    if not raw or not raw.strip():
        return None
    if not raw.strip().isdigit():
        abort(400)
    conta = ContaBancaria.query.filter_by(id=int(raw), user_id=user_id).first()
    if conta is None:
        abort(404)
    return conta.id


def parse_meta_id(raw: str | None, user_id: int) -> int | None:
    """Id de meta patrimonial do formulário. None se vazio; 404 se não for do usuário."""
    if not raw or not raw.strip():
        return None
    if not raw.strip().isdigit():
        abort(400)
    meta = MetaPatrimonial.query.filter_by(id=int(raw), user_id=user_id).first()
    if meta is None:
        abort(404)
    return meta.id


def parse_date_br(raw: str | None) -> date | None:
    """Data ISO (AAAA-MM-DD) vinda de <input type="date">. None se vazia; 400 se inválida."""
    if not raw or not raw.strip():
        return None
    try:
        return datetime.strptime(raw.strip(), "%Y-%m-%d").date()
    except ValueError:
        abort(400)


def parse_decimal_br(raw: str | None, minimum: Decimal | None = ZERO) -> Decimal:
    """Valor monetário aceitando '1.234,56', '1234.56' e 'R$ 10'. Vazio = zero; inválido ou abaixo do mínimo = 400.
    minimum=None aceita negativos (ex.: saldo inicial de conta no cheque especial)."""
    if raw is None or not raw.strip():
        if minimum is not None and minimum > ZERO:
            abort(400)
        return ZERO
    texto = raw.replace("R$", "").replace(" ", "").strip()
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    if not _DECIMAL_RE.match(texto):
        abort(400)
    try:
        valor = Decimal(texto).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        abort(400)
    if minimum is not None and valor < minimum:
        abort(400)
    return valor


def parse_int(raw: str | None, default: int | None = None, minimum: int | None = None, maximum: int | None = None) -> int:
    """Inteiro com faixa opcional. Vazio usa o default; inválido ou fora da faixa = 400."""
    if raw is None or not str(raw).strip():
        if default is None:
            abort(400)
        return default
    texto = str(raw).strip()
    if not re.fullmatch(r"-?\d+", texto):
        abort(400)
    valor = int(texto)
    if (minimum is not None and valor < minimum) or (maximum is not None and valor > maximum):
        abort(400)
    return valor
