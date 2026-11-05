from __future__ import annotations
from datetime import datetime
from flask import Blueprint, request, redirect, url_for, session
from app.models import db, ZERO, to_decimal, get_today_br, Investimento, MetaPatrimonial, Movimentacao
from app.blueprints.auth import normal_user_required

investments_bp = Blueprint("investments", __name__)

@investments_bp.route("/investimento/add", methods=["POST"])
@normal_user_required
def add_investimento():
    meta_id = request.form.get("meta_id")
    data_ap_str = request.form.get("data_aporte")
    data_ap = datetime.strptime(data_ap_str, "%Y-%m-%d").date() if data_ap_str else get_today_br()
    v = to_decimal(request.form.get("valor_aporte"))
    
    db.session.add(Investimento(
        user_id=session["user_id"],
        ativo=(request.form.get("ativo") or "").strip().upper(),
        tipo=request.form.get("tipo", "Renda Fixa"),
        taxa_rendimento=(request.form.get("taxa_rendimento") or "").strip(),
        valor_aporte=v,
        valor_atual=v,
        data_aporte=data_ap,
        meta_id=int(meta_id) if (meta_id and meta_id.isdigit()) else None
    ))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/investimento/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_investimento(id: int):
    i = Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    i.ativo = (request.form.get("ativo") or "").strip().upper()
    i.tipo = request.form.get("tipo", i.tipo)
    i.taxa_rendimento = (request.form.get("taxa_rendimento") or "").strip()
    i.valor_aporte = to_decimal(request.form.get("valor_aporte"))
    i.valor_atual = to_decimal(request.form.get("valor_atual"))
    data_ap_str = request.form.get("data_aporte")
    if data_ap_str:
        i.data_aporte = datetime.strptime(data_ap_str, "%Y-%m-%d").date()
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/investimento/<int:id>/update", methods=["POST"])
@normal_user_required
def update_investimento(id: int):
    inv = Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    novo_valor = to_decimal(request.form.get("valor_atual"))
    if novo_valor >= ZERO:
        inv.valor_atual = novo_valor
        db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/investimento/<int:id>/resgatar", methods=["POST"])
@normal_user_required
def resgatar_investimento(id: int):
    inv = Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.add(Movimentacao(
        user_id=session["user_id"],
        descricao=f"Resgate: {inv.ativo}",
        categoria="Investimentos",
        valor=inv.valor_atual,
        data_registro=get_today_br()
    ))
    inv.resgatado = True
    inv.meta_id = None 
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/investimento/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_investimento(id: int):
    inv = Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.delete(inv)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/meta/add", methods=["POST"])
@normal_user_required
def add_meta():
    try:
        prazo = int(request.form.get("prazo_meses", 12))
    except (ValueError, TypeError):
        prazo = 12
    db.session.add(MetaPatrimonial(
        user_id=session["user_id"],
        objetivo=(request.form.get("objetivo") or "").strip(),
        valor_alvo=to_decimal(request.form.get("valor_alvo")),
        prazo_meses=prazo
    ))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/meta/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_meta(id: int):
    m = MetaPatrimonial.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    m.objetivo = (request.form.get("objetivo") or "").strip()
    m.valor_alvo = to_decimal(request.form.get("valor_alvo"))
    try:
        m.prazo_meses = int(request.form.get("prazo_meses", 12))
    except (ValueError, TypeError):
        pass
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/meta/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_meta(id: int):
    m = MetaPatrimonial.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    for inv in m.aportes:
        inv.meta_id = None
    db.session.delete(m)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

