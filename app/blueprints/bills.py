from __future__ import annotations
import uuid
from decimal import Decimal
from flask import Blueprint, request, redirect, url_for, session, abort
from app.models import db, ContaPagar
from app.services.financial_service import adicionar_meses
from app.services.parcelas import dividir_em_parcelas
from app.blueprints.auth import normal_user_required
from app.services.input_parsing import (
    parse_conta_bancaria_id, parse_date_br, parse_decimal_br, parse_int
)
from app.services.regras import aplicar_regra, regras_do_usuario

bills_bp = Blueprint("bills", __name__)


def _adicionar_parcelas(uid, conta_id, descricao, categoria, valor_total, venc_ini, total_parc, parc_ini):
    """Cria as parcelas restantes (de parc_ini até total_parc); a soma das parcelas é exatamente valor_total."""
    parc_ini = min(parc_ini, total_parc)
    grp = str(uuid.uuid4())[:8]
    partes = dividir_em_parcelas(valor_total, total_parc)
    for i, num in enumerate(range(parc_ini, total_parc + 1)):
        db.session.add(ContaPagar(
            user_id=uid,
            conta_bancaria_id=conta_id,
            descricao=f"{descricao} ({num}/{total_parc})",
            categoria=categoria,
            valor=partes[num - 1],
            data_vencimento=adicionar_meses(venc_ini, i),
            pago=False,
            parcela_atual=num,
            total_parcelas=total_parc,
            grupo_recorrencia_id=grp
        ))

@bills_bp.route("/conta/add", methods=["POST"])
@normal_user_required
def add_conta():
    descricao = request.form.get("descricao", "").strip()
    resp = request.form.get("responsavel", "").strip()
    if resp:
        descricao = f"{descricao} [Resp: {resp}]"
    
    uid = session["user_id"]
    categoria = aplicar_regra(descricao, request.form.get("categoria"), regras_do_usuario(uid))
    valor_total = parse_decimal_br(request.form.get("valor"), minimum=Decimal("0.01"))
    venc_ini = parse_date_br(request.form.get("data_vencimento"))
    tipo = request.form.get("tipo_lancamento", "unico")
    total_parc = parse_int(request.form.get("total_parcelas"), default=1, minimum=1, maximum=60)
    parc_ini = parse_int(request.form.get("parcela_inicial"), default=1, minimum=1, maximum=60)

    if not descricao or venc_ini is None:
        abort(400)
    conta_id = parse_conta_bancaria_id(request.form.get("conta_bancaria_id"), session["user_id"])

    if tipo == "parcelado" and total_parc > 1:
        _adicionar_parcelas(uid, conta_id, descricao, categoria, valor_total, venc_ini, total_parc, parc_ini)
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
    descricao = request.form.get("descricao", "").strip()
    if not descricao:
        abort(400)
    valor = request.form.get("valor")
    venc = parse_date_br(request.form.get("data_vencimento"))
    c.descricao = descricao
    c.categoria = request.form.get("categoria") or c.categoria
    if valor is not None and valor.strip():
        c.valor = parse_decimal_br(valor, minimum=Decimal("0.01"))
    c.conta_bancaria_id = parse_conta_bancaria_id(request.form.get("conta_bancaria_id"), session["user_id"])
    if venc is not None:
        c.data_vencimento = venc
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

