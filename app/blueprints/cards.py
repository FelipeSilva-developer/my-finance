from __future__ import annotations
import uuid
from datetime import datetime
from decimal import Decimal
from flask import Blueprint, render_template, request, redirect, url_for, session, abort
from app.models import db, get_today_br, CartaoCredito, DespesaCartao, ContaBancaria
from app.services.financial_service import calcular_fatura
from app.services.parcelas import dividir_em_parcelas
from app.blueprints.auth import normal_user_required
from app.services.input_parsing import (
    parse_conta_bancaria_id, parse_date_br, parse_decimal_br, parse_int
)

cards_bp = Blueprint("cards", __name__)

@cards_bp.route("/meus_cartoes", methods=["GET"])
@normal_user_required
def meus_cartoes():
    uid = session["user_id"]
    cartoes = CartaoCredito.query.filter_by(user_id=uid).all()
    contas_bancarias = ContaBancaria.query.filter_by(user_id=uid, ativo=True).order_by(ContaBancaria.nome).all()
    return render_template("meus_cartoes.html", cartoes=cartoes, contas_bancarias=contas_bancarias)

@cards_bp.route("/cartao/add", methods=["POST"])
@normal_user_required
def add_cartao():
    uid = session["user_id"]
    nome = (request.form.get("nome") or "").strip()
    if not nome:
        abort(400)
    db.session.add(CartaoCredito(
        user_id=uid,
        nome=nome,
        limite=parse_decimal_br(request.form.get("limite"), minimum=Decimal("0.01")),
        dia_fechamento=parse_int(request.form.get("dia_fechamento"), default=5, minimum=1, maximum=31),
        dia_vencimento=parse_int(request.form.get("dia_vencimento"), default=10, minimum=1, maximum=31),
        conta_pagamento_id=parse_conta_bancaria_id(request.form.get("conta_pagamento_id"), uid),
    ))
    db.session.commit()
    return redirect(url_for("cards.meus_cartoes"))

@cards_bp.route("/cartao/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_cartao(id: int):
    uid = session["user_id"]
    c = CartaoCredito.query.filter_by(id=id, user_id=uid).first_or_404()
    nome = (request.form.get("nome") or "").strip()
    if not nome:
        abort(400)
    c.nome = nome
    c.limite = parse_decimal_br(request.form.get("limite"), minimum=Decimal("0.01"))
    c.dia_fechamento = parse_int(request.form.get("dia_fechamento"), default=c.dia_fechamento, minimum=1, maximum=31)
    c.dia_vencimento = parse_int(request.form.get("dia_vencimento"), default=c.dia_vencimento, minimum=1, maximum=31)
    c.conta_pagamento_id = parse_conta_bancaria_id(request.form.get("conta_pagamento_id"), uid)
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
    cid = parse_int(request.form.get("cartao_id"), minimum=1)
    descricao = (request.form.get("descricao") or "").strip()
    if not descricao:
        abort(400)
    resp = (request.form.get("responsavel") or "").strip()
    if resp:
        descricao = f"{descricao} [Resp: {resp}]"

    valor_t = parse_decimal_br(request.form.get("valor"), minimum=Decimal("0.01"))
    cat = request.form.get("categoria") or "Outros"
    t_parc = parse_int(request.form.get("total_parcelas"), default=1, minimum=1, maximum=60)

    cartao = CartaoCredito.query.filter_by(id=cid, user_id=session["user_id"]).first_or_404()
    d_compra = parse_date_br(request.form.get("data_compra")) or get_today_br()
    grp = str(uuid.uuid4())[:8] if t_parc > 1 else None
    partes = dividir_em_parcelas(valor_t, t_parc)

    for i in range(t_parc):
        mf, yf = calcular_fatura(d_compra, cartao.dia_fechamento, i)
        parc_desc = f"{descricao} ({i+1}/{t_parc})" if t_parc > 1 else descricao
        db.session.add(DespesaCartao(
            user_id=session["user_id"],
            descricao=parc_desc,
            valor=partes[i],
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
    descricao = (request.form.get("descricao") or "").strip()
    if not descricao:
        abort(400)
    valor = parse_decimal_br(request.form.get("valor"), minimum=Decimal("0.01"))
    dc.descricao = descricao
    dc.valor = valor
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

