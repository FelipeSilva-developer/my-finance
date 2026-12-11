from __future__ import annotations
from decimal import Decimal
from flask import Blueprint, request, redirect, url_for, session, abort
from app.models import db, get_today_br, Movimentacao
from app.blueprints.auth import normal_user_required
from app.services.input_parsing import parse_conta_bancaria_id, parse_date_br, parse_decimal_br
from app.services.regras import aplicar_regra, regras_do_usuario

transactions_bp = Blueprint("transactions", __name__)

@transactions_bp.route("/receita/add", methods=["POST"])
@normal_user_required
def add_receita():
    uid = session["user_id"]
    descricao = (request.form.get("descricao") or "").strip()
    if not descricao:
        abort(400)
    categoria = aplicar_regra(descricao, request.form.get("categoria"), regras_do_usuario(uid))
    valor = parse_decimal_br(request.form.get("valor"), minimum=Decimal("0.01"))
    data_mov = parse_date_br(request.form.get("data")) or get_today_br()
    conta_id = parse_conta_bancaria_id(request.form.get("conta_bancaria_id"), uid)

    db.session.add(Movimentacao(
        user_id=session["user_id"],
        conta_bancaria_id=conta_id,
        descricao=descricao,
        categoria=categoria,
        valor=valor,
        data_registro=data_mov
    ))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=data_mov.month, year=data_mov.year, tab="tab-receitas"))

@transactions_bp.route("/receita/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_receita(id: int):
    uid = session["user_id"]
    m = Movimentacao.query.filter_by(id=id, user_id=uid).first_or_404()
    descricao = (request.form.get("descricao") or "").strip()
    if not descricao:
        abort(400)
    m.descricao = descricao
    m.categoria = request.form.get("categoria") or "Outros"
    m.valor = parse_decimal_br(request.form.get("valor"), minimum=Decimal("0.01"))
    m.conta_bancaria_id = parse_conta_bancaria_id(request.form.get("conta_bancaria_id"), uid)
    data_nova = parse_date_br(request.form.get("data"))
    if data_nova:
        m.data_registro = data_nova
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=m.data_registro.month, year=m.data_registro.year, tab="tab-receitas"))

@transactions_bp.route("/receita/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_receita(id: int):
    m = Movimentacao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    mo, yr = m.data_registro.month, m.data_registro.year
    db.session.delete(m)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=mo, year=yr, tab="tab-receitas"))

