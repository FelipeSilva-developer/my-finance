from __future__ import annotations
from datetime import datetime
from flask import Blueprint, request, redirect, url_for, session
from app.models import db, to_decimal, get_today_br, Movimentacao
from app.blueprints.auth import normal_user_required

transactions_bp = Blueprint("transactions", __name__)

@transactions_bp.route("/receita/add", methods=["POST"])
@normal_user_required
def add_receita():
    descricao = request.form.get("descricao", "").strip()
    categoria = request.form.get("categoria") or "Outros"
    valor = to_decimal(request.form.get("valor"))
    data_str = request.form.get("data")
    data_mov = datetime.strptime(data_str, "%Y-%m-%d").date() if data_str else get_today_br()
    conta_id_raw = request.form.get("conta_bancaria_id")
    conta_id = int(conta_id_raw) if conta_id_raw and conta_id_raw.isdigit() else None
    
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
    m = Movimentacao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    m.descricao = request.form.get("descricao", "").strip()
    m.categoria = request.form.get("categoria") or "Outros"
    m.valor = to_decimal(request.form.get("valor"))
    conta_id_raw = request.form.get("conta_bancaria_id")
    m.conta_bancaria_id = int(conta_id_raw) if conta_id_raw and conta_id_raw.isdigit() else None
    data_str = request.form.get("data")
    if data_str:
        m.data_registro = datetime.strptime(data_str, "%Y-%m-%d").date()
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

