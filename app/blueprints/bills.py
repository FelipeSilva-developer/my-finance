from __future__ import annotations
import uuid
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from flask import Blueprint, request, redirect, url_for, session
from app.models import db, ZERO, to_decimal, ContaPagar
from app.services.financial_service import adicionar_meses
from app.blueprints.auth import normal_user_required

bills_bp = Blueprint("bills", __name__)

@bills_bp.route("/conta/add", methods=["POST"])
@normal_user_required
def add_conta():
    descricao = request.form.get("descricao", "").strip()
    resp = request.form.get("responsavel", "").strip()
    if resp:
        descricao = f"{descricao} [Resp: {resp}]"
    
    categoria = request.form.get("categoria", "Outros")
    valor_total = to_decimal(request.form.get("valor"))
    venc_str = request.form.get("data_vencimento")
    tipo = request.form.get("tipo_lancamento", "unico")
    try:
        total_parc = int(request.form.get("total_parcelas", 1))
    except (ValueError, TypeError):
        total_parc = 1
    try:
        parc_ini = int(request.form.get("parcela_inicial", 1))
    except (ValueError, TypeError):
        parc_ini = 1

    if not descricao or valor_total <= ZERO or not venc_str:
        return redirect(url_for("dashboard.dashboard", tab="tab-cronograma"))
    venc_ini = datetime.strptime(venc_str, "%Y-%m-%d").date()
    conta_id_raw = request.form.get("conta_bancaria_id")
    conta_id = int(conta_id_raw) if conta_id_raw and conta_id_raw.isdigit() else None

    if tipo == "parcelado" and total_parc > 1:
        if parc_ini > total_parc:
            parc_ini = total_parc
        grp = str(uuid.uuid4())[:8]
        v_parc = (valor_total / Decimal(total_parc)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        for i, num in enumerate(range(parc_ini, total_parc + 1)):
            db.session.add(ContaPagar(
                user_id=session["user_id"],
                conta_bancaria_id=conta_id,
                descricao=f"{descricao} ({num}/{total_parc})",
                categoria=categoria,
                valor=v_parc,
                data_vencimento=adicionar_meses(venc_ini, i),
                pago=False,
                parcela_atual=num,
                total_parcelas=total_parc,
                grupo_recorrencia_id=grp
            ))
    elif tipo == "assinatura":
        grp = "ass_" + str(uuid.uuid4())[:8]
        for i in range(60):
            db.session.add(ContaPagar(
                user_id=session["user_id"],
                conta_bancaria_id=conta_id,
                descricao=f"{descricao} (Assinatura)",
                categoria=categoria,
                valor=valor_total,
                data_vencimento=adicionar_meses(venc_ini, i),
                pago=False,
                parcela_atual=i + 1,
                total_parcelas=999,
                grupo_recorrencia_id=grp
            ))
    else:
        db.session.add(ContaPagar(
            user_id=session["user_id"],
            conta_bancaria_id=conta_id,
            descricao=descricao,
            categoria=categoria,
            valor=valor_total,
            data_vencimento=venc_ini,
            pago=False
        ))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=venc_ini.month, year=venc_ini.year, tab="tab-cronograma"))

@bills_bp.route("/conta/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_conta(id: int):
    c = ContaPagar.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    c.descricao = request.form.get("descricao", "").strip()
    c.categoria = request.form.get("categoria") or c.categoria
    c.valor = to_decimal(request.form.get("valor"))
    conta_id_raw = request.form.get("conta_bancaria_id")
    c.conta_bancaria_id = int(conta_id_raw) if conta_id_raw and conta_id_raw.isdigit() else None
    v_str = request.form.get("data_vencimento")
    if v_str:
        c.data_vencimento = datetime.strptime(v_str, "%Y-%m-%d").date()
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=c.data_vencimento.month, year=c.data_vencimento.year, tab="tab-cronograma"))

@bills_bp.route("/conta/<int:conta_id>/toggle", methods=["POST"])
@normal_user_required
def toggle_conta(conta_id: int):
    c = ContaPagar.query.filter_by(id=conta_id, user_id=session["user_id"]).first_or_404()
    c.pago = not c.pago
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=c.data_vencimento.month, year=c.data_vencimento.year, tab="tab-cronograma"))

@bills_bp.route("/conta/<int:conta_id>/delete", methods=["POST"])
@normal_user_required
def delete_conta(conta_id: int):
    c = ContaPagar.query.filter_by(id=conta_id, user_id=session["user_id"]).first_or_404()
    m, y = c.data_vencimento.month, c.data_vencimento.year
    if request.form.get("deletar_tudo") == "sim" and c.grupo_recorrencia_id:
        ContaPagar.query.filter_by(
            user_id=session["user_id"],
            grupo_recorrencia_id=c.grupo_recorrencia_id,
            pago=False
        ).delete()
    else:
        db.session.delete(c)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", month=m, year=y, tab="tab-cronograma"))

