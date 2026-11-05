from __future__ import annotations
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from flask import Blueprint, request, redirect, url_for, session, flash
from app.models import db, ZERO, to_decimal, Divida
from app.blueprints.auth import normal_user_required

debts_bp = Blueprint("debts", __name__)

def _format_brl(val: object) -> str:
    dec = to_decimal(val)
    prefix = "- R$ " if dec < 0 else "R$ "
    return prefix + f"{abs(dec):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

@debts_bp.route("/divida/add", methods=["POST"])
@normal_user_required
def add_divida():
    tipo = request.form.get("tipo", "eu_devo")
    descricao = (request.form.get("descricao") or "").strip()
    credor = (request.form.get("credor") or "").strip()
    valor_total = to_decimal(request.form.get("valor_total"))
    valor_pago = to_decimal(request.form.get("valor_pago"))
    try:
        total_parc = int(request.form.get("total_parcelas", 1))
    except (ValueError, TypeError):
        total_parc = 1
    try:
        parc_pagas = int(request.form.get("parcelas_pagas", 0))
    except (ValueError, TypeError):
        parc_pagas = 0
    valor_parc = to_decimal(request.form.get("valor_parcela"))
    venc_str = request.form.get("data_vencimento")
    data_venc = datetime.strptime(venc_str, "%Y-%m-%d").date() if venc_str else None

    if valor_parc <= ZERO and total_parc > 0 and valor_total > ZERO:
        valor_parc = (valor_total / Decimal(total_parc)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    quitada = (valor_pago >= valor_total and valor_total > ZERO) or (total_parc > 0 and parc_pagas >= total_parc)

    v_acordo_str = request.form.get("valor_acordo")
    valor_acordo = to_decimal(v_acordo_str) if (v_acordo_str and v_acordo_str.strip() != "") else None
    condicoes_acordo = (request.form.get("condicoes_acordo") or "").strip() or None
    val_acordo_str = request.form.get("validade_acordo")
    validade_acordo = datetime.strptime(val_acordo_str, "%Y-%m-%d").date() if val_acordo_str else None
    link_acordo = (request.form.get("link_acordo") or "").strip() or None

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
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))

@debts_bp.route("/divida/<int:id>/pagar", methods=["POST"])
@normal_user_required
def amortizar_divida(id: int):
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
            flash(f"Abatimento de {_format_brl(valor_abatimento)} registrado com sucesso!", "success")
    
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))

@debts_bp.route("/divida/<int:id>/liquidar_acordo", methods=["POST"])
@normal_user_required
def liquidar_acordo_divida(id: int):
    d = Divida.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    if d.valor_acordo and to_decimal(d.valor_acordo) > ZERO:
        economia = to_decimal(d.valor_total) - to_decimal(d.valor_acordo)
        d.economia_gerada = economia if economia > ZERO else ZERO
        d.valor_pago = d.valor_acordo
        d.parcelas_pagas = d.total_parcelas
        d.quitada = True
        db.session.commit()
        flash(
            f"🎉 Acordo Aceito com Sucesso! Você liquidou a dívida '{d.descricao}' por {_format_brl(d.valor_acordo)} e economizou {_format_brl(d.economia_gerada)}!",
            "success"
        )
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))

@debts_bp.route("/divida/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_divida(id: int):
    d = Divida.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    d.tipo = request.form.get("tipo", d.tipo)
    d.descricao = (request.form.get("descricao") or "").strip() or d.descricao
    d.credor = (request.form.get("credor") or "").strip()
    d.valor_total = to_decimal(request.form.get("valor_total"))
    d.valor_pago = to_decimal(request.form.get("valor_pago"))
    try:
        d.total_parcelas = int(request.form.get("total_parcelas", 1))
    except (ValueError, TypeError):
        pass
    try:
        d.parcelas_pagas = int(request.form.get("parcelas_pagas", 0))
    except (ValueError, TypeError):
        pass
    d.valor_parcela = to_decimal(request.form.get("valor_parcela"))
    venc_str = request.form.get("data_vencimento")
    if venc_str:
        d.data_vencimento = datetime.strptime(venc_str, "%Y-%m-%d").date()
    
    v_acordo_str = request.form.get("valor_acordo")
    d.valor_acordo = to_decimal(v_acordo_str) if (v_acordo_str and v_acordo_str.strip() != "") else None
    d.condicoes_acordo = (request.form.get("condicoes_acordo") or "").strip() or None
    val_acordo_str = request.form.get("validade_acordo")
    d.validade_acordo = datetime.strptime(val_acordo_str, "%Y-%m-%d").date() if val_acordo_str else None
    d.link_acordo = (request.form.get("link_acordo") or "").strip() or None

    d.quitada = (d.valor_pago >= d.valor_total and d.valor_total > ZERO) or (d.total_parcelas > 0 and d.parcelas_pagas >= d.total_parcelas)
    db.session.commit()
    flash("Dívida atualizada com sucesso!", "success")
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))

@debts_bp.route("/divida/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_divida(id: int):
    d = Divida.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.delete(d)
    db.session.commit()
    flash("Registro de dívida removido.", "info")
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))

