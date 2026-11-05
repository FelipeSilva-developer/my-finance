from __future__ import annotations
import uuid
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from flask import Blueprint, render_template, request, redirect, url_for, session
from app.models import db, ZERO, to_decimal, get_today_br, CartaoCredito, DespesaCartao
from app.services.financial_service import calcular_fatura
from app.blueprints.auth import normal_user_required

cards_bp = Blueprint("cards", __name__)

@cards_bp.route("/meus_cartoes", methods=["GET"])
@normal_user_required
def meus_cartoes():
    cartoes = CartaoCredito.query.filter_by(user_id=session["user_id"]).all()
    return render_template("meus_cartoes.html", cartoes=cartoes)

@cards_bp.route("/cartao/add", methods=["POST"])
@normal_user_required
def add_cartao():
    nome = request.form.get("nome", "").strip()
    limite = to_decimal(request.form.get("limite"))
    try:
        dia_fechamento = int(request.form.get("dia_fechamento", 5))
    except (ValueError, TypeError):
        dia_fechamento = 5
    try:
        dia_vencimento = int(request.form.get("dia_vencimento", 10))
    except (ValueError, TypeError):
        dia_vencimento = 10

    if nome and limite > ZERO:
        db.session.add(CartaoCredito(
            user_id=session["user_id"],
            nome=nome,
            limite=limite,
            dia_fechamento=dia_fechamento,
            dia_vencimento=dia_vencimento
        ))
        db.session.commit()
    return redirect(url_for("cards.meus_cartoes"))

@cards_bp.route("/cartao/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_cartao(id: int):
    c = CartaoCredito.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    c.nome = request.form.get("nome", "").strip()
    c.limite = to_decimal(request.form.get("limite"))
    try:
        c.dia_fechamento = int(request.form.get("dia_fechamento", 5))
    except (ValueError, TypeError):
        pass
    try:
        c.dia_vencimento = int(request.form.get("dia_vencimento", 10))
    except (ValueError, TypeError):
        pass
    db.session.commit()
    return redirect(url_for("cards.meus_cartoes"))

@cards_bp.route("/cartao/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_cartao(id: int):
    c = CartaoCredito.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.delete(c)
    db.session.commit()
    return redirect(url_for("cards.meus_cartoes"))

@cards_bp.route("/cartao/despesa/add", methods=["POST"])
@normal_user_required
def add_despesa_cartao():
    try:
        cid = int(request.form.get("cartao_id", 0))
    except (ValueError, TypeError):
        cid = 0
    descricao = request.form.get("descricao", "").strip()
    resp = request.form.get("responsavel", "").strip()
    if resp:
        descricao = f"{descricao} [Resp: {resp}]"
    
    valor_t = to_decimal(request.form.get("valor"))
    d_str = request.form.get("data_compra")
    cat = request.form.get("categoria") or "Outros"
    try:
        t_parc = int(request.form.get("total_parcelas", 1))
    except (ValueError, TypeError):
        t_parc = 1
    if t_parc < 1:
        t_parc = 1

    cartao = CartaoCredito.query.filter_by(id=cid, user_id=session["user_id"]).first_or_404()
    d_compra = datetime.strptime(d_str, "%Y-%m-%d").date() if d_str else get_today_br()
    grp = str(uuid.uuid4())[:8] if t_parc > 1 else None
    v_parc = (valor_t / Decimal(t_parc)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    for i in range(t_parc):
        mf, yf = calcular_fatura(d_compra, cartao.dia_fechamento, i)
        parc_desc = f"{descricao} ({i+1}/{t_parc})" if t_parc > 1 else descricao
        db.session.add(DespesaCartao(
            user_id=session["user_id"],
            descricao=parc_desc,
            valor=v_parc,
            data_compra=d_compra,
            mes_fatura=mf,
            ano_fatura=yf,
            parcela_atual=i + 1,
            total_parcelas=t_parc,
            categoria=cat,
            pago=False,
            cartao_id=cid,
            grupo_id=grp
        ))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=d_compra.month, year=d_compra.year, tab="tab-cartao"))

@cards_bp.route("/cartao/despesa/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_despesa_cartao(id: int):
    dc = DespesaCartao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    dc.descricao = request.form.get("descricao", "").strip()
    dc.valor = to_decimal(request.form.get("valor"))
    dc.categoria = request.form.get("categoria") or "Outros"
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=dc.mes_fatura, year=dc.ano_fatura, tab="tab-cartao"))

@cards_bp.route("/cartao/despesa/<int:id>/toggle", methods=["POST"])
@normal_user_required
def toggle_despesa_cartao(id: int):
    dc = DespesaCartao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    dc.pago = not dc.pago
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=dc.mes_fatura, year=dc.ano_fatura, tab="tab-cartao"))

@cards_bp.route("/cartao/despesa/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_despesa_cartao(id: int):
    dc = DespesaCartao.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    m, y = dc.mes_fatura, dc.ano_fatura
    if request.form.get("deletar_tudo") == "sim" and dc.grupo_id:
        DespesaCartao.query.filter_by(
            user_id=session["user_id"],
            grupo_id=dc.grupo_id
        ).delete()
    else:
        db.session.delete(dc)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=m, year=y, tab="tab-cartao"))

@cards_bp.route("/fatura/<int:cartao_id>/<int:mes>/<int:ano>/toggle", methods=["POST"])
@normal_user_required
def toggle_fatura(cartao_id: int, mes: int, ano: int):
    ds = DespesaCartao.query.filter_by(
        user_id=session["user_id"],
        cartao_id=cartao_id,
        mes_fatura=mes,
        ano_fatura=ano
    ).all()
    if ds:
        p = not all(d.pago for d in ds)
        for d in ds:
            d.pago = p
        db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=mes, year=ano, tab="tab-cronograma"))

