from __future__ import annotations
from datetime import datetime
from flask import Blueprint, request, redirect, url_for, session, flash, render_template
from app.models import db, to_decimal, ZERO, get_today_br, ContaBancaria, TransferenciaInterna
from app.blueprints.auth import normal_user_required

accounts_bp = Blueprint("accounts", __name__)

@accounts_bp.route("/contas/add", methods=["POST"])
@normal_user_required
def add_conta():
    user_id = session["user_id"]
    nome = request.form.get("nome", "").strip()
    tipo = request.form.get("tipo", "corrente").strip()
    instituicao = request.form.get("instituicao", "").strip()
    saldo_inicial = to_decimal(request.form.get("saldo_inicial"))
    cor = request.form.get("cor", "#2563eb").strip()

    if not nome:
        flash("O nome da conta é obrigatório.", "warning")
        return redirect(url_for("dashboard.dashboard", tab="tab-contas"))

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
    if request.form.get("saldo_inicial") is not None:
        conta.saldo_inicial = to_decimal(request.form.get("saldo_inicial"))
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
    try:
        origem_id = int(request.form.get("conta_origem_id", 0))
        destino_id = int(request.form.get("conta_destino_id", 0))
    except (TypeError, ValueError):
        flash("Contas de origem e destino inválidas.", "warning")
        return redirect(url_for("dashboard.dashboard", tab="tab-contas"))

    if origem_id == destino_id:
        flash("A conta de origem e a de destino não podem ser iguais.", "warning")
        return redirect(url_for("dashboard.dashboard", tab="tab-contas"))

    valor = to_decimal(request.form.get("valor"))
    if valor <= ZERO:
        flash("O valor da transferência deve ser maior que zero.", "warning")
        return redirect(url_for("dashboard.dashboard", tab="tab-contas"))

    data_str = request.form.get("data")
    data_transf = datetime.strptime(data_str, "%Y-%m-%d").date() if data_str else get_today_br()
    descricao = request.form.get("descricao", "Transferência interna").strip() or "Transferência interna"

    # Confirma que ambas as contas pertencem ao usuário
    conta_origem = ContaBancaria.query.filter_by(id=origem_id, user_id=user_id).first()
    conta_destino = ContaBancaria.query.filter_by(id=destino_id, user_id=user_id).first()

    if not conta_origem or not conta_destino:
        flash("Conta de origem ou destino não encontrada.", "warning")
        return redirect(url_for("dashboard.dashboard", tab="tab-contas"))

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

