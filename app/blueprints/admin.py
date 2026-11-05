from __future__ import annotations
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash
from app.models import (
    db, ZERO, to_decimal, User, Categoria, OrcamentoMensal,
    ContaPagar, Movimentacao, DespesaCartao
)
from app.blueprints.auth import admin_required, normal_user_required

admin_bp = Blueprint("admin", __name__)

@admin_bp.route("/configuracoes", methods=["GET"])
@admin_required
def configuracoes():
    categorias_despesa = Categoria.query.filter(Categoria.tipo.like('despesa%')).order_by(Categoria.nome.asc()).all()
    categorias_receita = Categoria.query.filter_by(tipo='receita').order_by(Categoria.nome.asc()).all()
    usuarios = User.query.all()
    return render_template(
        "config.html",
        categorias_despesa=categorias_despesa,
        categorias_receita=categorias_receita,
        usuarios=usuarios
    )

@admin_bp.route("/admin/user/add", methods=["POST"])
@admin_required
def add_user():
    username = (request.form.get("username") or "").strip()
    senha = request.form.get("senha")
    if username and senha:
        if not User.query.filter_by(username=username).first():
            db.session.add(User(
                username=username,
                password_hash=generate_password_hash(senha),
                is_admin=(request.form.get("is_admin") == "sim"),
                created_at=datetime.now(timezone.utc)
            ))
            db.session.commit()
            flash("Usuário criado com sucesso!", "success")
        else:
            flash("Este nome de usuário já existe.", "error")
    return redirect(url_for("admin.configuracoes"))

@admin_bp.route("/admin/user/<int:id>/edit", methods=["POST"])
@admin_required
def edit_user(id: int):
    user = db.get_or_404(User, id)
    senha = request.form.get("senha")
    if senha:
        user.password_hash = generate_password_hash(senha)
        db.session.commit()
        flash(f"Senha do usuário {user.username} atualizada!", "success")
    return redirect(url_for("admin.configuracoes"))

@admin_bp.route("/admin/user/<int:id>/delete", methods=["POST"])
@admin_required
def delete_user(id: int):
    if id == session["user_id"]:
        flash("Operação negada.", "error")
    else:
        user = db.get_or_404(User, id)
        db.session.delete(user)
        db.session.commit()
    return redirect(url_for("admin.configuracoes"))

@admin_bp.route("/categoria/add", methods=["POST"])
@admin_required
def add_categoria():
    nome = (request.form.get("nome") or "").strip()
    tipo_base = request.form.get("tipo", "despesa")
    if tipo_base == "despesa":
        macro = request.form.get("macro_grupo", "essencial")
        tipo_final = f"despesa_{macro}"
    else:
        tipo_final = "receita"

    if nome and not Categoria.query.filter_by(nome=nome, tipo=tipo_final).first():
        db.session.add(Categoria(nome=nome, tipo=tipo_final))
        db.session.commit()
    return redirect(url_for("admin.configuracoes"))

@admin_bp.route("/categoria/<int:id>/edit", methods=["POST"])
@admin_required
def edit_categoria(id: int):
    cat = db.get_or_404(Categoria, id)
    old_nome = cat.nome
    novo_nome = (request.form.get("nome") or "").strip()
    if "despesa" in cat.tipo:
        macro = request.form.get("macro_grupo", "essencial")
        cat.tipo = f"despesa_{macro}"
    if novo_nome and novo_nome != old_nome:
        if not Categoria.query.filter(Categoria.nome == novo_nome, Categoria.tipo == cat.tipo, Categoria.id != id).first():
            cat.nome = novo_nome
            ContaPagar.query.filter_by(categoria=old_nome).update({"categoria": novo_nome})
            Movimentacao.query.filter_by(categoria=old_nome).update({"categoria": novo_nome})
            DespesaCartao.query.filter_by(categoria=old_nome).update({"categoria": novo_nome})
            OrcamentoMensal.query.filter_by(categoria=old_nome).update({"categoria": novo_nome})
    db.session.commit()
    flash("Categoria atualizada com sucesso!", "success")
    return redirect(url_for("admin.configuracoes"))

@admin_bp.route("/categoria/<int:id>/delete", methods=["POST"])
@admin_required
def delete_categoria(id: int):
    cat = db.get_or_404(Categoria, id)
    db.session.delete(cat)
    db.session.commit()
    return redirect(url_for("admin.configuracoes"))

@admin_bp.route("/orcamento/add", methods=["POST"])
@normal_user_required
def add_orcamento():
    categoria = request.form.get("categoria")
    limite = to_decimal(request.form.get("limite"))
    if categoria and limite > ZERO:
        orc = OrcamentoMensal.query.filter_by(user_id=session["user_id"], categoria=categoria).first()
        if orc:
            orc.limite = limite
        else:
            db.session.add(OrcamentoMensal(user_id=session["user_id"], categoria=categoria, limite=limite))
        db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-visao"))

@admin_bp.route("/orcamento/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_orcamento(id: int):
    orc = OrcamentoMensal.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.delete(orc)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-visao"))

@admin_bp.route("/orcamento/auto", methods=["POST"])
@normal_user_required
def auto_orcamento():
    renda = to_decimal(request.form.get("renda_base_hidden", "0"))
    perfil = request.form.get("perfil_orcamento_hidden")

    if renda <= ZERO:
        flash("Informe uma renda válida para aplicar o Orçamento Automático.", "error")
        return redirect(url_for("dashboard.dashboard", tab="tab-visao"))

    if perfil == 'aposentadoria':
        p_ess, p_laz, p_fut = Decimal('0.40'), Decimal('0.20'), Decimal('0.40')
    elif perfil == 'dividas':
        p_ess, p_laz, p_fut = Decimal('0.60'), Decimal('0.10'), Decimal('0.30')
    else:
        p_ess, p_laz, p_fut = Decimal('0.50'), Decimal('0.30'), Decimal('0.20')

    teto_ess = renda * p_ess
    teto_laz = renda * p_laz
    teto_fut = renda * p_fut

    cats = Categoria.query.filter(Categoria.tipo.like('despesa%')).all()
    cat_ess = [c for c in cats if 'essencial' in c.tipo or c.tipo == 'despesa']
    cat_laz = [c for c in cats if 'lazer' in c.tipo]
    cat_fut = [c for c in cats if 'futuro' in c.tipo]

    def distribuir(lista_cats: list[Categoria], valor_total: Decimal) -> None:
        if not lista_cats:
            return
        v_cat = (valor_total / Decimal(len(lista_cats))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        for c in lista_cats:
            orc = OrcamentoMensal.query.filter_by(user_id=session["user_id"], categoria=c.nome).first()
            if orc:
                orc.limite = v_cat
            else:
                db.session.add(OrcamentoMensal(user_id=session["user_id"], categoria=c.nome, limite=v_cat))

    distribuir(cat_ess, teto_ess)
    distribuir(cat_laz, teto_laz)
    distribuir(cat_fut, teto_fut)

    db.session.commit()
    flash("Orçamento Automático distribuído e salvo com sucesso!", "success")
    return redirect(url_for("dashboard.dashboard", tab="tab-visao"))
