from __future__ import annotations
from decimal import Decimal
from flask import Blueprint, request, redirect, url_for, session, flash, abort
from app.models import db, get_today_br, ContaBancaria, TransferenciaInterna
from app.blueprints.auth import normal_user_required
from app.services.input_parsing import parse_conta_bancaria_id, parse_date_br, parse_decimal_br

accounts_bp = Blueprint("accounts", __name__)

CENTAVO_MINIMO = Decimal("0.01")


def _conta_obrigatoria(raw: str | None, user_id: int) -> int:
    """Id de conta do usuário: vazio ou inválido = 400; conta de outro usuário = 404."""
    conta_id = parse_conta_bancaria_id(raw, user_id)
    if conta_id is None:
        abort(400)
    return conta_id


@accounts_bp.route("/contas/add", methods=["POST"])
@normal_user_required
def add_conta():
    user_id = session["user_id"]
    nome = request.form.get("nome", "").strip()
    tipo = request.form.get("tipo", "corrente").strip()
    instituicao = request.form.get("instituicao", "").strip()
    saldo_inicial = parse_decimal_br(request.form.get("saldo_inicial"), minimum=None)
    cor = request.form.get("cor", "#2563eb").strip()

    if not nome:
        abort(400)

    conta = ContaBancaria(
        user_id=user_id,
        nome=nome,
        tipo=tipo,
        instituicao=instituicao,
        saldo_inicial=saldo_inicial,
        cor=cor,
        ativo=True
    )
    db.session.add(conta)
    db.session.commit()
    flash("Conta bancária criada com sucesso.", "success")
    return redirect(url_for("dashboard.dashboard", tab="tab-contas"))

@accounts_bp.route("/contas/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_conta(id: int):
    user_id = session["user_id"]
    conta = ContaBancaria.query.filter_by(id=id, user_id=user_id).first_or_404()

    nome = request.form.get("nome", "").strip()
    if nome:
        conta.nome = nome
    conta.tipo = request.form.get("tipo", conta.tipo).strip()
    conta.instituicao = request.form.get("instituicao", conta.instituicao).strip()
    saldo_raw = request.form.get("saldo_inicial")
    if saldo_raw is not None and saldo_raw.strip():
        conta.saldo_inicial = parse_decimal_br(saldo_raw, minimum=None)
    if request.form.get("cor"):
        conta.cor = request.form.get("cor").strip()

    db.session.commit()
    flash("Conta bancária atualizada com sucesso.", "success")
    return redirect(url_for("dashboard.dashboard", tab="tab-contas"))

@accounts_bp.route("/contas/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_conta(id: int):
    user_id = session["user_id"]
    conta = ContaBancaria.query.filter_by(id=id, user_id=user_id).first_or_404()

    # Se houver movimentações ou transferências vinculadas, desativa a conta em vez de apagar
    if conta.movimentacoes or conta.contas_pagar or conta.transferencias_enviadas or conta.transferencias_recebidas:
        conta.ativo = False
        db.session.commit()
        flash("Conta desativada com sucesso para preservar o histórico financeiro.", "info")
    else:
        db.session.delete(conta)
        db.session.commit()
        flash("Conta excluída com sucesso.", "success")

    return redirect(url_for("dashboard.dashboard", tab="tab-contas"))

@accounts_bp.route("/transferencia/add", methods=["POST"])
@normal_user_required
def add_transferencia():
    user_id = session["user_id"]
    origem_id = _conta_obrigatoria(request.form.get("conta_origem_id"), user_id)
    destino_id = _conta_obrigatoria(request.form.get("conta_destino_id"), user_id)
    if origem_id == destino_id:
        abort(400)
    valor = parse_decimal_br(request.form.get("valor"), minimum=CENTAVO_MINIMO)
    data_transf = parse_date_br(request.form.get("data")) or get_today_br()
    descricao = (request.form.get("descricao") or "").strip() or "Transferência interna"

    transf = TransferenciaInterna(
        user_id=user_id,
        conta_origem_id=origem_id,
        conta_destino_id=destino_id,
        valor=valor,
        data_transferencia=data_transf,
        descricao=descricao
    )
    db.session.add(transf)
    db.session.commit()
    flash("Transferência interna realizada com sucesso.", "success")
    return redirect(url_for("dashboard.dashboard", tab="tab-contas"))

@accounts_bp.route("/transferencia/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_transferencia(id: int):
    user_id = session["user_id"]
    transf = TransferenciaInterna.query.filter_by(id=id, user_id=user_id).first_or_404()
    db.session.delete(transf)
    db.session.commit()
    flash("Transferência cancelada com sucesso.", "success")
    return redirect(url_for("dashboard.dashboard", tab="tab-contas"))
