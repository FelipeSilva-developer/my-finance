from __future__ import annotations
from flask import Blueprint, request, redirect, url_for, session, flash
from app.models import db, get_today_br, Bem, Investimento, MetaPatrimonial, Movimentacao
from app.blueprints.auth import normal_user_required
from app.services.input_parsing import (
    parse_conta_bancaria_id, parse_date_br, parse_decimal_br, parse_meta_id, parse_int
)

investments_bp = Blueprint("investments", __name__)

MAX_PRAZO_MESES = 600

@investments_bp.route("/investimento/add", methods=["POST"])
@normal_user_required
def add_investimento():
    uid = session["user_id"]
    data_ap = parse_date_br(request.form.get("data_aporte")) or get_today_br()
    v = parse_decimal_br(request.form.get("valor_aporte"))
    db.session.add(Investimento(
        user_id=uid,
        ativo=(request.form.get("ativo") or "").strip().upper(),
        tipo=request.form.get("tipo", "Renda Fixa"),
        taxa_rendimento=(request.form.get("taxa_rendimento") or "").strip(),
        valor_aporte=v,
        valor_atual=v,
        data_aporte=data_ap,
        meta_id=parse_meta_id(request.form.get("meta_id"), uid),
        conta_bancaria_id=parse_conta_bancaria_id(request.form.get("conta_bancaria_id"), uid),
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
    valor_aporte = parse_decimal_br(request.form.get("valor_aporte"))
    valor_atual = parse_decimal_br(request.form.get("valor_atual"))
    data_aporte = parse_date_br(request.form.get("data_aporte"))
    i.valor_aporte = valor_aporte
    i.valor_atual = valor_atual
    if data_aporte is not None:
        i.data_aporte = data_aporte
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/investimento/<int:id>/update", methods=["POST"])
@normal_user_required
def update_investimento(id: int):
    inv = Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    inv.valor_atual = parse_decimal_br(request.form.get("valor_atual"))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/investimento/<int:id>/resgatar", methods=["POST"])
@normal_user_required
def resgatar_investimento(id: int):
    inv = Investimento.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    if inv.resgatado:
        flash("Este investimento já foi resgatado.", "warning")
        return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))
    db.session.add(Movimentacao(
        user_id=session["user_id"],
        conta_bancaria_id=inv.conta_bancaria_id,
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

TIPOS_BEM = ("Imóvel", "Veículo", "Outro")


def _dados_bem() -> dict:
    tipo = request.form.get("tipo")
    return dict(
        descricao=(request.form.get("descricao") or "").strip()[:80],
        tipo=tipo if tipo in TIPOS_BEM else "Outro",
        valor_atual=parse_decimal_br(request.form.get("valor_atual")),
        atualizado_em=get_today_br(),
    )


@investments_bp.route("/bem/add", methods=["POST"])
@normal_user_required
def add_bem():
    db.session.add(Bem(user_id=session["user_id"], **_dados_bem()))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))


@investments_bp.route("/bem/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_bem(id: int):
    bem = Bem.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    for campo, valor in _dados_bem().items():
        setattr(bem, campo, valor)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))


@investments_bp.route("/bem/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_bem(id: int):
    bem = Bem.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.delete(bem)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))


@investments_bp.route("/meta/add", methods=["POST"])
@normal_user_required
def add_meta():
    db.session.add(MetaPatrimonial(
        user_id=session["user_id"],
        objetivo=(request.form.get("objetivo") or "").strip(),
        valor_alvo=parse_decimal_br(request.form.get("valor_alvo")),
        prazo_meses=parse_int(request.form.get("prazo_meses"), default=12, minimum=1, maximum=MAX_PRAZO_MESES)
    ))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-patrimonio"))

@investments_bp.route("/meta/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_meta(id: int):
    m = MetaPatrimonial.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    valor_alvo = parse_decimal_br(request.form.get("valor_alvo"))
    prazo = parse_int(request.form.get("prazo_meses"), default=m.prazo_meses, minimum=1, maximum=MAX_PRAZO_MESES)
    m.objetivo = (request.form.get("objetivo") or "").strip()
    m.valor_alvo = valor_alvo
    m.prazo_meses = prazo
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

